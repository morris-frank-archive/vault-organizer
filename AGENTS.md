# vault-organizer

1. The agent receives only the explicitly reviewed catalog. Use synthetic data for development and tests.
2. Keep the plan declarative. Bulk edits cover names and personal folders. Username and URL changes require individual local approval.
3. Edit existing personal items by ID through the Bitwarden CLI. Preserve every field outside the approved change.

`vault_organizer.py` is the stdlib-only CLI. `tests/` covers its privacy and edit boundaries.
Install development tools with `mise install` and run the CI gate with `mise run check`.
