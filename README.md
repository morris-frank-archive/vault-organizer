<img src="icons/icon.png" align="left" width="128" hspace="16" alt="vault-organizer icon">

<h3>vault-organizer</h3>

<p>
  <sub>LOCAL VAULT CLEANUP</sub>
  <br>
  <strong>Organize your Bitwarden or Vaultwarden items from a catalog you can review before sharing.</strong>
  <br>
  <br>
  <img src="https://img.shields.io/badge/status-local-8EDE3D?style=flat-square&amp;labelColor=16211B" alt="Local">
  <img src="https://img.shields.io/badge/python-3.13-1AB172?style=flat-square&amp;labelColor=16211B" alt="Python 3.13">
  <img src="https://img.shields.io/badge/surface-CLI-8EDE3D?style=flat-square&amp;labelColor=16211B" alt="CLI">
</p>

<br clear="left">

- [What it does](#what-it-does)
- [Install](#install)
- [Usage](#usage)
- [Development](#development)

## What it does

A local CLI for personal items. It previews item renames and folder moves for
batch approval, then offers individual approval for every username and URL
edit. It writes approved changes to the existing item through `bw`.

## Install

Run `mise install` in the checkout. Install the
[Bitwarden CLI](https://bitwarden.com/help/cli/) separately so `bw` is on PATH.

## Usage

Use a private OS account or isolated environment inaccessible to the agent.
Keep the CLI profile, session, state directory, and review terminal there.
Avoid shell tracing and terminal recording. Unlock a dedicated CLI profile
in that environment. Start with a synthetic vault.

```sh
umask 077
export BITWARDENCLI_APPDATA_DIR=/absolute/private/path/bw-profile
bw config server https://your-vault.example
bw login
export BW_SESSION="$(bw unlock --raw)"
state=/absolute/private/path/catalog-run
uv run --script vault_organizer.py --state "$state" catalog --include-labels --include-hosts
```

The optional flags include titles and folder names, and HTTP(S) hostnames,
respectively. Both can reveal private information. Review and redact
`catalog.json` before sharing a copy. Keep `private.json` local. The catalog
starts from allowlisted fields and carries neither saved usernames nor full URLs.

Ask the agent for a JSON plan using the catalog's actual ID and item IDs:

```json
{
  "catalog_id": "copy from catalog.json",
  "changes": [
    {
      "id": "copy item ID from catalog.json",
      "name": "Example service",
      "folder": "Services",
      "review_username": true,
      "review_urls": true
    }
  ]
}
```

Each item ID can appear once. All change fields are optional. Set `folder`
to null to move an item out of a folder. A new named folder is created on
apply. Review flags ask you to enter any new value locally. URL review
allows keeping, replacing, removing, or adding a target. New and replacement
URLs use Exact match. Username edits only change the value stored in the vault.

```sh
uv run --script vault_organizer.py --state "$state" review /path/to/plan.json
uv run --script vault_organizer.py --state "$state" apply /path/to/plan.json
bw lock
unset BW_SESSION
```

Apply checks item revisions before writing. If a batch stops partway through,
read the count of acknowledged edits, check the vault, and make a fresh
catalog for the remaining items.

## Development

Run `mise run check`. Use fabricated entries for testing. See [AGENTS.md](AGENTS.md).
