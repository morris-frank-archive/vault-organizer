# vault-organizer

1. The agent receives only the catalog the user shares. Use synthetic data for development and tests.
2. Keep the plan declarative. Bulk edits cover names and personal folders. Username and URL changes require individual local approval.
3. Edit existing personal items by ID through the Bitwarden CLI. Preserve every field outside the approved change.

`vault_organizer.py` is the stdlib-only CLI. `tests/` covers its privacy and edit boundaries.
Install development tools with `mise install` and run the CI gate with `mise run check`.

The formula is HEAD-only. Don't add release tarballs or a version bump workflow unless asked.

## Shipping

A change is done when it is installed, not when the files are edited. Unless the user says
otherwise, carry every change through without asking again: `mise run check`, commit to
`main`, push (the formula is HEAD-only, so the push is the release), then update the local
install with `brew upgrade --fetch-HEAD vault-organizer`. Force-pushes and history rewrites still need
explicit confirmation.
