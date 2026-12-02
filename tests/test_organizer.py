import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from vault_organizer import OrganizerError, apply, catalog, load_plan, review_login


class OrganizerTest(unittest.TestCase):
    def test_catalog_allowlists_fields_and_keeps_id_mapping_private(self):
        item = {
            "id": "real-item-id",
            "type": 1,
            "revisionDate": "version",
            "name": "Example Login",
            "folderId": "folder-id",
            "notes": "private-note",
            "login": {
                "username": "private-user",
                "password": "private-value",
                "uris": [{"uri": "https://url-user:private-token@example.invalid/reset?token=private-query"}],
            },
        }
        folders = [{"id": "folder-id", "name": "Example Folder"}]
        shared_item = {**item, "organizationId": "org-id"}
        with tempfile.TemporaryDirectory() as root:
            for labels, hosts in [(False, False), (True, True)]:
                state = Path(root) / str(labels)
                with patch("vault_organizer.bw", side_effect=[folders, [item, shared_item]]):
                    catalog(state, ["server", "user"], labels, hosts)
                public = (state / "catalog.json").read_text()
                [row] = json.loads(public)["items"]
                expected = {"id": row["id"], "type": 1, "has_username": True, "url_count": 1}
                if labels:
                    expected.update(name="Example Login", folder="Example Folder", hosts=["example.invalid"])
                self.assertEqual(row, expected)
                self.assertNotIn("real-item-id", public)
                self.assertEqual(
                    json.loads((state / "private.json").read_text())["entries"][row["id"]],
                    ["real-item-id", "version"],
                )

    def test_plan_rejects_agent_supplied_login_values(self):
        private = {"catalog_id": "test", "entries": {"known": ["real", "version"]}}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "plan.json"
            for field in ("username", "uris", "login", "password"):
                with self.subTest(field=field):
                    plan = {"catalog_id": "test", "changes": [{"id": "known", field: "value"}]}
                    path.write_text(json.dumps(plan))
                    with self.assertRaisesRegex(OrganizerError, "unsupported field"):
                        load_plan(path, private)

    def test_url_and_username_require_individual_approval(self):
        login = {"username": "current", "uris": [{"uri": "https://example.invalid", "match": 2}]}
        change = {"review_username": True, "review_urls": True}
        for approval, expected in [
            (1, {}),
            (
                0,
                {
                    "username": "new",
                    "uris": [{"uri": "https://example.net", "match": 3}],
                },
            ),
        ]:
            with (
                patch("vault_organizer.choose", side_effect=[1, approval, 2, 1, approval, 0]),
                patch("builtins.input", side_effect=["new", "https://example.net"]),
            ):
                self.assertEqual(review_login(login, change), expected)

    def test_duplicate_trash_requires_per_item_approval_and_never_prints_secrets(self):
        items = [
            {"id": name, "name": name, "type": 1, "revisionDate": "1", "login": login}
            for name, login in [
                ("Current", {"password": "password-canary", "totp": "totp-canary"}),
                ("Old", {"password": "password-canary"}),
                ("Uncertain", {}),
            ]
        ]
        prepared = [({"duplicate_group": "account"}, item, item["name"], None, None) for item in items]
        for choices, answers, deleted in [
            ([], [], []),
            ([1, 2], [0, 1], [("delete", "item", "Old")]),
            ([0, 1, 2], [0, 0, 0], [("delete", "item", name) for name in ("Current", "Old", "Uncertain")]),
        ]:
            output = io.StringIO()
            with (
                patch("vault_organizer.bw", return_value=items) as bw,
                patch("vault_organizer.choose", side_effect=[choices, *answers]),
                redirect_stdout(output),
            ):
                apply(prepared, {}, bulk_approved=False)
            self.assertEqual([call.args for call in bw.call_args_list if call.args[0] == "delete"], deleted)
            for label in ("Matches 1", "Missing", "Differences to check: TOTP"):
                self.assertIn(label, output.getvalue())
            for secret in ("password-canary", "totp-canary"):
                self.assertNotIn(secret, output.getvalue())
