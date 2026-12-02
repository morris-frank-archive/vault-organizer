import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vault_organizer import OrganizerError, catalog, load_plan, review_login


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
        for approvals, expected in [
            (["new", "n", "r", "https://example.net", "n", ""], {}),
            (
                ["new", "y", "r", "https://example.net", "y", ""],
                {
                    "username": "new",
                    "uris": [{"uri": "https://example.net", "match": 3}],
                },
            ),
        ]:
            with patch("builtins.input", side_effect=approvals):
                self.assertEqual(review_login(login, change), expected)
