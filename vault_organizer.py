#!/usr/bin/env python3
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Review and apply organization changes from a separately shared catalog."""

import argparse
import base64
import json
import os
import stat
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

EXACT_URI_MATCH = 3


class OrganizerError(Exception):
    """An error safe to print without CLI output or secret fields."""


def render(value):
    return json.dumps(value, ensure_ascii=True)


def bw(*args, payload=None):
    data = base64.b64encode(render(payload).encode()) if payload is not None else b""
    result = subprocess.run(
        ["bw", *args],
        input=data,
        capture_output=True,
        check=False,
        timeout=120,
        env={**os.environ, "BW_NOINTERACTION": "true"},
    )
    if result.returncode:
        raise OrganizerError(f"Bitwarden failed during {' '.join(args[:2])}. CLI output was suppressed.")
    if args[0] != "sync":
        return json.loads(result.stdout)


def connect():
    profile = os.environ.get("BITWARDENCLI_APPDATA_DIR")
    if not profile or not Path(profile).is_absolute() or not os.environ.get("BW_SESSION"):
        raise OrganizerError(
            "Set an absolute BITWARDENCLI_APPDATA_DIR and unlock it with BW_SESSION in a private shell."
        )
    status = bw("status")
    if status.get("status") != "unlocked" or not status.get("userId"):
        raise OrganizerError("The isolated Bitwarden CLI profile is locked or logged out.")
    bw("sync")
    return [status.get("serverUrl"), status["userId"]]


def editable(item):
    return (
        not item.get("organizationId")
        and not item.get("deletedDate")
        and not item.get("archivedDate")
        and item.get("edit", True)
        and bool(item.get("revisionDate"))
    )


def host(uri):
    try:
        parts = urlsplit(uri)
        if parts.scheme in {"http", "https"}:
            return parts.hostname
    except ValueError:
        pass
    return None


def write_json(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(value, file, indent=2)
        file.write("\n")


def catalog(state, account, labels, hosts):
    folders = {f["id"]: f["name"] for f in bw("list", "folders")}
    catalog_id = uuid.uuid4().hex
    rows = []
    entries = {}
    for item in bw("list", "items"):
        if not editable(item):
            continue
        alias = uuid.uuid4().hex
        login = item.get("login") or {}
        urls = login.get("uris") or []
        row = {"id": alias, "type": item["type"]}
        if labels:
            row.update(name=item["name"], folder=folders.get(item.get("folderId")))
        if item["type"] == 1:
            row.update(has_username=bool(login.get("username")), url_count=len(urls))
            if hosts:
                row["hosts"] = [host(url["uri"]) for url in urls]
        rows.append(row)
        entries[alias] = [item["id"], item["revisionDate"]]
    state.mkdir(mode=0o700)
    write_json(state / "private.json", {"account": account, "catalog_id": catalog_id, "entries": entries})
    write_json(state / "catalog.json", {"catalog_id": catalog_id, "items": rows})
    print(f"Catalog contains {len(rows)} personal items. Review catalog.json before sharing it.")


def read_json(path):
    def unique_keys(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise OrganizerError("JSON contains a duplicate key.")
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def load_plan(plan_path, private):
    plan = read_json(plan_path)
    if (
        not isinstance(plan, dict)
        or set(plan) != {"catalog_id", "changes"}
        or plan["catalog_id"] != private["catalog_id"]
        or not isinstance(plan["changes"], list)
    ):
        raise OrganizerError("The plan must contain this catalog_id and a changes list.")
    seen = set()
    for change in plan["changes"]:
        if (
            not isinstance(change, dict)
            or not isinstance(change.get("id"), str)
            or change["id"] not in private["entries"]
            or change["id"] in seen
            or set(change) - {"id", "name", "folder", "review_username", "review_urls"}
        ):
            raise OrganizerError("The plan contains an unknown or duplicate item ID or an unsupported field.")
        seen.add(change["id"])
        for field in ("name", "folder"):
            if field in change and not (field == "folder" and change[field] is None):
                value = change[field]
                if not isinstance(value, str) or not value.strip() or not value.isprintable():
                    raise OrganizerError(f"Invalid {field} in the plan.")
        for flag in ("review_username", "review_urls"):
            if flag in change and type(change[flag]) is not bool:
                raise OrganizerError(f"{flag} must be a boolean.")
    return plan["changes"]


def get_current(item_id, revision):
    item = bw("get", "item", str(uuid.UUID(item_id)))
    if not editable(item) or item["id"] != item_id or item["revisionDate"] != revision:
        raise OrganizerError("An item changed since cataloging. Create a fresh catalog before applying.")
    return item


def prepare(changes, private, folders):
    prepared = []
    for change in changes:
        item_id, revision = private["entries"][change["id"]]
        item = get_current(item_id, revision)
        old_folder = next((name for name, ids in folders.items() if item.get("folderId") in ids), None)
        new_folder = change.get("folder", old_folder)
        new_name = change.get("name", item["name"])
        if new_folder != old_folder and len(folders.get(new_folder, [])) > 1:
            raise OrganizerError("A destination folder name is ambiguous. Use a unique folder name.")
        if (change.get("review_username") or change.get("review_urls")) and item["type"] != 1:
            raise OrganizerError("Username and URL review require login items.")
        print(f"{change['id'][:8]} {render(item['name'])}")
        if new_name != item["name"]:
            print(f"  Name {render(item['name'])} → {render(new_name)}")
        if new_folder != old_folder:
            marker = " (create)" if new_folder and new_folder not in folders else ""
            print(f"  Folder {render(old_folder)} → {render(new_folder)}{marker}")
        for field in ("username", "urls"):
            if change.get(f"review_{field}"):
                print(f"  Review {field} locally")
        prepared.append((change, item_id, revision, new_name, new_folder, old_folder))
    return prepared


def yes(prompt):
    return input(f"{prompt} [y/N] ").strip().lower() == "y"


def review_login(login, change):
    patches = {}
    if change.get("review_username"):
        print(f"  Saved username {render(login.get('username'))}")
        username = input("  New username (Enter to keep, /clear to remove) ")
        if username and yes("  Approve this username change?"):
            patches["username"] = None if username == "/clear" else username
    if change.get("review_urls"):
        urls = login.get("uris") or []
        updated = []
        for slot, url in enumerate(urls, 1):
            print(f"  URL {slot} {render(url['uri'])}, match {render(url.get('match'))}")
            action = input("  [Enter] keep, [r] replace, [d] remove ").strip().lower()
            if action == "d" and yes("  Approve removal of this URL?"):
                continue
            if action == "r":
                replacement = input("  New HTTP(S) URL (uses Exact match) ").strip()
                if replacement and valid_url(replacement) and yes("  Approve this URL replacement?"):
                    url = {"uri": replacement, "match": EXACT_URI_MATCH}
            updated.append(url)
        new_url = input("  Add an HTTP(S) URL with Exact match (Enter to skip) ").strip()
        if new_url and valid_url(new_url) and yes("  Approve adding this URL?"):
            updated.append({"uri": new_url, "match": EXACT_URI_MATCH})
        if updated != urls:
            patches["uris"] = updated
    return patches


def valid_url(value):
    try:
        parsed = urlsplit(value)
        if (
            host(value)
            and parsed.username is None
            and (parsed.port is None or parsed.port > 0)
            and "\\" not in value
            and not any(c.isspace() or not c.isprintable() for c in value)
        ):
            return True
    except ValueError:
        pass
    print("  Enter an HTTP(S) URL without embedded credentials. Change skipped.")
    return False


def current_folders():
    folders = {}
    for folder in bw("list", "folders"):
        if folder.get("id"):
            folders.setdefault(folder["name"], []).append(folder["id"])
    return folders


def apply(prepared, folders):
    bulk = any("name" in change or "folder" in change for change, *_ in prepared)
    bulk_approved = bulk and yes("Apply the displayed name and folder changes as a batch?")
    pending = []
    for change, item_id, revision, name, folder, old_folder in prepared:
        item = get_current(item_id, revision)
        if change.get("review_username") or change.get("review_urls"):
            print(f"Local review for {render(item['name'])}")
            patches = review_login(item["login"], change)
        else:
            patches = {}
        new_name = name if bulk_approved and name != item["name"] else None
        move = bulk_approved and folder != old_folder
        if patches or new_name is not None or move:
            pending.append((item_id, revision, new_name, move, folder, patches))

    if not pending:
        print("No changes applied.")
        return

    bw("sync")
    if any(move for _, _, _, move, _, _ in pending) and current_folders() != folders:
        raise OrganizerError("Folders changed during review. Preview the plan again before applying.")
    for item_id, revision, *_ in pending:
        get_current(item_id, revision)
    written = 0
    try:
        for item_id, revision, name, move, folder, patches in pending:
            item = get_current(item_id, revision)
            if name is not None:
                item["name"] = name
            if move:
                if folder is not None and folder not in folders:
                    created = bw("create", "folder", payload={"name": folder})
                    folders[folder] = [created["id"]]
                item["folderId"] = folders[folder][0] if folder is not None else None
            if patches:
                item["login"].update(patches)
            bw("edit", "item", item_id, payload=item)
            written += 1
    finally:
        print(f"Bitwarden acknowledged {written} of {len(pending)} item updates.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path, help="Private per-catalog directory outside agent access")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("catalog", help="Create a catalog and a private ID map")
    export.add_argument("--include-labels", action="store_true", help="Include item and folder names")
    export.add_argument("--include-hosts", action="store_true", help="Include HTTP(S) hostnames")
    for command in ("review", "apply"):
        commands.add_parser(command).add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "apply" and not sys.stdin.isatty():
            raise OrganizerError("Apply requires an interactive private terminal.")
        if args.command == "catalog":
            if args.state.exists():
                raise OrganizerError("Choose a fresh state directory for each catalog.")
            catalog(args.state, connect(), args.include_labels, args.include_hosts)
        else:
            if args.state.is_symlink() or stat.S_IMODE(args.state.stat().st_mode) != 0o700:
                raise OrganizerError("State must be a private directory with mode 0700.")
            private = read_json(args.state / "private.json")
            changes = load_plan(args.plan, private)
            if connect() != private["account"]:
                raise OrganizerError("The CLI account or server differs from the catalog.")
            folders = current_folders()
            prepared = prepare(changes, private, folders)
            if args.command == "apply":
                apply(prepared, folders)
    except OrganizerError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired, EOFError, KeyboardInterrupt):
        print("Operation stopped. Check the files, CLI session, and vault state locally.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
