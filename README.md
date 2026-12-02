<img src="icons/icon.png" align="left" width="128" hspace="16" alt="vault-organizer icon">

<h3>vault-organizer</h3>

<p>
  <sub>LOCAL VAULT CLEANUP</sub>
  <br>
  <strong>Organize your Bitwarden or Vaultwarden items from a catalog you can review before sharing.</strong>
  <br>
  <br>
  <a href="https://github.com/morris-frank/vault-organizer/actions/workflows/ci.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/morris-frank/vault-organizer/ci.yml?style=flat-square&amp;label=CI&amp;labelColor=16211B&amp;color=1AB172" alt="CI">
  </a>
  <img src="https://img.shields.io/badge/install-brew%20HEAD-8EDE3D?style=flat-square&amp;labelColor=16211B" alt="Installs with brew from HEAD">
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

```sh
brew tap morris-frank/vault-organizer https://github.com/morris-frank/vault-organizer
brew install --HEAD morris-frank/vault-organizer/vault-organizer
```

The formula pulls in `uv` and the [Bitwarden CLI](https://bitwarden.com/help/cli/) (`bw`).
Upgrade with `brew upgrade --fetch-HEAD vault-organizer`.

## Usage

Use a private OS account or isolated environment inaccessible to the agent.
Run `vault-organizer guide` from that terminal. Choose **Create a catalog**
and enter a private working directory. The guide handles Bitwarden sign-in
and asks which labels to include. Once you have the agent's plan, run the
same command, choose **Review an agent plan**, and use the same working directory.

Item names, folder names, and hostnames can reveal private information.
Choose which labels to include during catalog creation. Sharing the generated
prompt authorizes the agent to read the named `catalog.json`. Keep `private.json`
local. The catalog carries neither saved usernames nor full URLs.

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

For the individual steps, run `vault-organizer --help`.

Apply checks item revisions before writing. If a batch stops partway through,
read the count of acknowledged edits, check the vault, and make a fresh
catalog for the remaining items.

## Development

Run `mise run check`. Use fabricated entries for testing. See [AGENTS.md](AGENTS.md).
