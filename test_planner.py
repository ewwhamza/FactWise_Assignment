import json
from pathlib import Path
from django.conf import settings
from django.test import Client, TestCase

from planner.exceptions import ConflictError, NotFoundError, ValidationError
from planner.services import ProjectBoardImpl, TeamImpl, UserImpl


class ProjectPlannerTests(TestCase):
    def setUp(self):
        self.user_api = UserImpl()
        self.team_api = TeamImpl()
        self.board_api = ProjectBoardImpl()
        self.client = Client()

    def test_end_to_end_workflow_and_constraints(self):
        # 1. Users
        u1 = json.loads(self.user_api.create_user(json.dumps({"name": "alice", "display_name": "Alice W."})))["id"]
        u2 = json.loads(self.user_api.create_user(json.dumps({"name": "bob", "display_name": "Bob M."})))["id"]

        with self.assertRaises(ConflictError):
            self.user_api.create_user(json.dumps({"name": "alice", "display_name": "Duplicate"}))

        with self.assertRaises(ValidationError):
            self.user_api.update_user(json.dumps({"id": u1, "user": {"name": "alice_new"}}))

        self.user_api.update_user(json.dumps({"id": u1, "user": {"display_name": "Alice Wonderland"}}))
        desc = json.loads(self.user_api.describe_user(json.dumps({"id": u1})))
        self.assertEqual(desc["display_name"], "Alice Wonderland")

        # 2. Teams
        t1 = json.loads(
            self.team_api.create_team(json.dumps({"name": "Core Eng", "description": "Platform team", "admin": u1}))
        )["id"]
        self.team_api.add_users_to_team(json.dumps({"id": t1, "users": [u2]}))

        members = json.loads(self.team_api.list_team_users(json.dumps({"id": t1})))
        self.assertEqual({m["id"] for m in members}, {u1, u2})

        user_teams = json.loads(self.user_api.get_user_teams(json.dumps({"id": u2})))
        self.assertEqual(len(user_teams), 1)
        self.assertEqual(user_teams[0]["name"], "Core Eng")

        # 3. Boards & Tasks
        b1 = json.loads(
            self.board_api.create_board(
                json.dumps({"name": "Sprint 1", "description": "Initial release", "team_id": t1})
            )
        )["id"]

        task1 = json.loads(
            self.board_api.add_task(
                json.dumps(
                    {
                        "board_id": b1,
                        "title": "Design Schema",
                        "description": "Create relational models",
                        "user_id": u1,
                    }
                )
            )
        )["id"]

        # Cannot close board while task is still OPEN
        with self.assertRaises(ConflictError):
            self.board_api.close_board(json.dumps({"id": b1}))

        self.board_api.update_task_status(json.dumps({"id": task1, "status": "COMPLETE"}))

        # Export board report
        export_res = json.loads(self.board_api.export_board(json.dumps({"id": b1})))
        exported_path = Path(settings.OUT_DIR) / export_res["out_file"]
        self.assertTrue(exported_path.exists())
        content = exported_path.read_text(encoding="utf-8")
        self.assertIn("SPRINT 1", content)
        self.assertIn("Design Schema", content)
        exported_path.unlink(missing_ok=True)

        # Close board succeeds now
        close_res = json.loads(self.board_api.close_board(json.dumps({"id": b1})))
        self.assertEqual(close_res["status"], "CLOSED")

        # Cannot add task to CLOSED board
        with self.assertRaises(ConflictError):
            self.board_api.add_task(
                json.dumps({"board_id": b1, "title": "Late Task", "description": "Nope", "user_id": u2})
            )

    def test_django_http_endpoints(self):
        resp = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "charlie", "display_name": "Charlie"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("id", resp.json())