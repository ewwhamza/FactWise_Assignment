import json
import re
from pathlib import Path
from django.conf import settings
from django.db import IntegrityError, transaction

from project_board_base import ProjectBoardBase
from team_base import TeamBase
from user_base import UserBase
from planner.exceptions import ConflictError, NotFoundError, ValidationError
from planner.models import Board, Task, Team, User, current_timestamp


def _parse_json(request: str) -> dict:
    if not isinstance(request, str):
        raise ValidationError("Request payload must be a JSON string.")
    try:
        data = json.loads(request)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid JSON payload: {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationError("JSON payload must decode to an object.")
    return data


def _require_str(data: dict, field: str, max_len: int | None = None, allow_empty: bool = False) -> str:
    if field not in data or not isinstance(data[field], str):
        raise ValidationError(f"Field '{field}' is required and must be a string.")
    value = data[field].strip()
    if not allow_empty and not value:
        raise ValidationError(f"Field '{field}' cannot be empty.")
    if max_len is not None and len(value) > max_len:
        raise ValidationError(f"Field '{field}' exceeds maximum length of {max_len} characters.")
    return value


class UserImpl(UserBase):
    """Concrete implementation of UserBase backed by Django ORM."""

    def create_user(self, request: str) -> str:
        data = _parse_json(request)
        name = _require_str(data, "name", max_len=64)
        display_name = _require_str(data, "display_name", max_len=64)

        if User.objects.filter(name=name).exists():
            raise ConflictError(f"User with name '{name}' already exists.")

        try:
            user = User.objects.create(name=name, display_name=display_name)
        except IntegrityError as exc:
            raise ConflictError(f"User with name '{name}' already exists.") from exc

        return json.dumps({"id": user.id})

    def list_users(self) -> str:
        users = User.objects.all().order_by("creation_time", "name")
        result = [
            {
                "name": u.name,
                "display_name": u.display_name,
                "creation_time": u.creation_time,
            }
            for u in users
        ]
        return json.dumps(result)

    def describe_user(self, request: str) -> str:
        data = _parse_json(request)
        user_id = _require_str(data, "id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist as exc:
            raise NotFoundError(f"User with id '{user_id}' does not exist.") from exc

        return json.dumps(
            {
                "name": user.name,
                "display_name": user.display_name,
                "description": user.display_name,  # Included to match docstring typo safely
                "creation_time": user.creation_time,
            }
        )

    def update_user(self, request: str) -> str:
        data = _parse_json(request)
        user_id = _require_str(data, "id")

        if "user" not in data or not isinstance(data["user"], dict):
            raise ValidationError("Field 'user' is required and must be an object.")
        user_payload = data["user"]

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist as exc:
            raise NotFoundError(f"User with id '{user_id}' does not exist.") from exc

        if "name" in user_payload and user_payload["name"] is not None:
            new_name = _require_str(user_payload, "name", max_len=64)
            if new_name != user.name:
                raise ValidationError("User 'name' cannot be updated.")

        if "display_name" in user_payload and user_payload["display_name"] is not None:
            user.display_name = _require_str(user_payload, "display_name", max_len=128)
            user.save(update_fields=["display_name"])

        return json.dumps({"id": user.id})

    def get_user_teams(self, request: str) -> str:
        data = _parse_json(request)
        user_id = _require_str(data, "id")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist as exc:
            raise NotFoundError(f"User with id '{user_id}' does not exist.") from exc

        teams = user.teams.all().order_by("creation_time", "name")
        result = [
            {
                "name": t.name,
                "description": t.description,
                "creation_time": t.creation_time,
            }
            for t in teams
        ]
        return json.dumps(result)


class TeamImpl(TeamBase):
    """Concrete implementation of TeamBase backed by Django ORM."""

    MAX_TEAM_USERS = 50

    def create_team(self, request: str) -> str:
        data = _parse_json(request)
        name = _require_str(data, "name", max_len=64)
        description = _require_str(data, "description", max_len=128, allow_empty=True)
        admin_id = _require_str(data, "admin")

        try:
            admin_user = User.objects.get(id=admin_id)
        except User.DoesNotExist as exc:
            raise NotFoundError(f"Admin user with id '{admin_id}' does not exist.") from exc

        if Team.objects.filter(name=name).exists():
            raise ConflictError(f"Team with name '{name}' already exists.")

        with transaction.atomic():
            team = Team.objects.create(
                name=name,
                description=description,
                admin=admin_user,
            )
            # Admin is automatically added as a team member
            team.members.add(admin_user)

        return json.dumps({"id": team.id})

    def list_teams(self) -> str:
        teams = Team.objects.select_related("admin").all().order_by("creation_time", "name")
        result = [
            {
                "name": t.name,
                "description": t.description,
                "creation_time": t.creation_time,
                "admin": t.admin.id,
            }
            for t in teams
        ]
        return json.dumps(result)

    def describe_team(self, request: str) -> str:
        data = _parse_json(request)
        team_id = _require_str(data, "id")

        try:
            team = Team.objects.select_related("admin").get(id=team_id)
        except Team.DoesNotExist as exc:
            raise NotFoundError(f"Team with id '{team_id}' does not exist.") from exc

        return json.dumps(
            {
                "name": team.name,
                "description": team.description,
                "creation_time": team.creation_time,
                "admin": team.admin.id,
            }
        )

    def update_team(self, request: str) -> str:
        data = _parse_json(request)
        team_id = _require_str(data, "id")

        if "team" not in data or not isinstance(data["team"], dict):
            raise ValidationError("Field 'team' is required and must be an object.")
        team_payload = data["team"]

        try:
            team = Team.objects.get(id=team_id)
        except Team.DoesNotExist as exc:
            raise NotFoundError(f"Team with id '{team_id}' does not exist.") from exc

        updated_fields = []

        if "name" in team_payload and team_payload["name"] is not None:
            new_name = _require_str(team_payload, "name", max_len=64)
            if new_name != team.name and Team.objects.filter(name=new_name).exists():
                raise ConflictError(f"Team with name '{new_name}' already exists.")
            team.name = new_name
            updated_fields.append("name")

        if "description" in team_payload and team_payload["description"] is not None:
            team.description = _require_str(team_payload, "description", max_len=128, allow_empty=True)
            updated_fields.append("description")

        if "admin" in team_payload and team_payload["admin"] is not None:
            new_admin_id = _require_str(team_payload, "admin")
            try:
                new_admin = User.objects.get(id=new_admin_id)
            except User.DoesNotExist as exc:
                raise NotFoundError(f"Admin user with id '{new_admin_id}' does not exist.") from exc

            if not team.members.filter(id=new_admin.id).exists():
                if team.members.count() >= self.MAX_TEAM_USERS:
                    raise ValidationError(f"Team cannot exceed {self.MAX_TEAM_USERS} users.")
                team.members.add(new_admin)

            team.admin = new_admin
            updated_fields.append("admin")

        if updated_fields:
            team.save(update_fields=updated_fields)

        return json.dumps({"id": team.id})

    def add_users_to_team(self, request: str) -> str:
        data = _parse_json(request)
        team_id = _require_str(data, "id")
        user_ids = data.get("users")

        if not isinstance(user_ids, list) or not user_ids:
            raise ValidationError("Field 'users' must be a non-empty list of user IDs.")
        if len(user_ids) > self.MAX_TEAM_USERS:
            raise ValidationError(f"Cannot add more than {self.MAX_TEAM_USERS} users at once.")

        try:
            team = Team.objects.get(id=team_id)
        except Team.DoesNotExist as exc:
            raise NotFoundError(f"Team with id '{team_id}' does not exist.") from exc

        unique_ids = list(dict.fromkeys(user_ids))
        users = list(User.objects.filter(id__in=unique_ids))
        if len(users) != len(unique_ids):
            found_ids = {u.id for u in users}
            missing = [uid for uid in unique_ids if uid not in found_ids]
            raise NotFoundError(f"Users not found: {missing}")

        existing_ids = set(team.members.values_list("id", flat=True))
        new_users = [u for u in users if u.id not in existing_ids]

        if len(existing_ids) + len(new_users) > self.MAX_TEAM_USERS:
            raise ValidationError(f"Team membership cannot exceed {self.MAX_TEAM_USERS} users.")

        if new_users:
            team.members.add(*new_users)

        return json.dumps({"id": team.id, "member_count": team.members.count()})

    def remove_users_from_team(self, request: str) -> str:
        data = _parse_json(request)
        team_id = _require_str(data, "id")
        user_ids = data.get("users")

        if not isinstance(user_ids, list) or not user_ids:
            raise ValidationError("Field 'users' must be a non-empty list of user IDs.")
        if len(user_ids) > self.MAX_TEAM_USERS:
            raise ValidationError(f"Cannot remove more than {self.MAX_TEAM_USERS} users at once.")

        try:
            team = Team.objects.get(id=team_id)
        except Team.DoesNotExist as exc:
            raise NotFoundError(f"Team with id '{team_id}' does not exist.") from exc

        unique_ids = list(dict.fromkeys(user_ids))
        if team.admin_id in unique_ids:
            raise ValidationError("Cannot remove the team admin from the team. Reassign admin first.")

        users = list(User.objects.filter(id__in=unique_ids))
        if len(users) != len(unique_ids):
            found_ids = {u.id for u in users}
            missing = [uid for uid in unique_ids if uid not in found_ids]
            raise NotFoundError(f"Users not found: {missing}")

        team.members.remove(*users)
        return json.dumps({"id": team.id, "member_count": team.members.count()})

    def list_team_users(self, request: str) -> str:
        data = _parse_json(request)
        team_id = _require_str(data, "id")

        try:
            team = Team.objects.get(id=team_id)
        except Team.DoesNotExist as exc:
            raise NotFoundError(f"Team with id '{team_id}' does not exist.") from exc

        members = team.members.all().order_by("name")
        result = [
            {
                "id": u.id,
                "name": u.name,
                "display_name": u.display_name,
            }
            for u in members
        ]
        return json.dumps(result)


class ProjectBoardImpl(ProjectBoardBase):
    """Concrete implementation of ProjectBoardBase backed by Django ORM."""

    VALID_TASK_STATUSES = {Task.STATUS_OPEN, Task.STATUS_IN_PROGRESS, Task.STATUS_COMPLETE}

    def create_board(self, request: str) -> str:
        data = _parse_json(request)
        name = _require_str(data, "name", max_len=64)
        description = _require_str(data, "description", max_len=128, allow_empty=True)
        team_id = _require_str(data, "team_id")
        creation_time = (
            _require_str(data, "creation_time", max_len=64)
            if "creation_time" in data and data["creation_time"]
            else current_timestamp()
        )

        try:
            team = Team.objects.get(id=team_id)
        except Team.DoesNotExist as exc:
            raise NotFoundError(f"Team with id '{team_id}' does not exist.") from exc

        if Board.objects.filter(team=team, name=name).exists():
            raise ConflictError(f"Board '{name}' already exists for team '{team.name}'.")

        board = Board.objects.create(
            name=name,
            description=description,
            team=team,
            creation_time=creation_time,
            status=Board.STATUS_OPEN,
        )
        return json.dumps({"id": board.id})

    def close_board(self, request: str) -> str:
        data = _parse_json(request)
        board_id = _require_str(data, "id")

        try:
            board = Board.objects.get(id=board_id)
        except Board.DoesNotExist as exc:
            raise NotFoundError(f"Board with id '{board_id}' does not exist.") from exc

        if board.status == Board.STATUS_CLOSED:
            raise ConflictError(f"Board '{board_id}' is already closed.")

        incomplete_tasks = board.tasks.exclude(status=Task.STATUS_COMPLETE).count()
        if incomplete_tasks > 0:
            raise ConflictError(
                f"Cannot close board '{board_id}': {incomplete_tasks} task(s) are not COMPLETE."
            )

        board.status = Board.STATUS_CLOSED
        board.end_time = current_timestamp()
        board.save(update_fields=["status", "end_time"])

        return json.dumps({"id": board.id, "status": board.status, "end_time": board.end_time})

    def add_task(self, request: str) -> str:
        data = _parse_json(request)
        board_id = _require_str(data, "board_id")
        title = _require_str(data, "title", max_len=64)
        description = _require_str(data, "description", max_len=128, allow_empty=True)
        user_id = _require_str(data, "user_id")
        creation_time = (
            _require_str(data, "creation_time", max_len=64)
            if "creation_time" in data and data["creation_time"]
            else current_timestamp()
        )

        try:
            board = Board.objects.select_related("team").get(id=board_id)
        except Board.DoesNotExist as exc:
            raise NotFoundError(f"Board with id '{board_id}' does not exist.") from exc

        if board.status != Board.STATUS_OPEN:
            raise ConflictError(f"Cannot add task: board '{board_id}' is {board.status}.")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist as exc:
            raise NotFoundError(f"User with id '{user_id}' does not exist.") from exc

        if not board.team.members.filter(id=user.id).exists():
            raise ValidationError(
                f"User '{user.name}' is not a member of team '{board.team.name}'."
            )

        if Task.objects.filter(board=board, title=title).exists():
            raise ConflictError(f"Task '{title}' already exists on board '{board.name}'.")

        task = Task.objects.create(
            title=title,
            description=description,
            board=board,
            user=user,
            creation_time=creation_time,
            status=Task.STATUS_OPEN,
        )
        return json.dumps({"id": task.id})

    def update_task_status(self, request: str) -> str:
        data = _parse_json(request)
        task_id = _require_str(data, "id")
        status = _require_str(data, "status").upper()

        if status not in self.VALID_TASK_STATUSES:
            raise ValidationError(
                f"Invalid status '{status}'. Must be one of {sorted(self.VALID_TASK_STATUSES)}."
            )

        try:
            task = Task.objects.select_related("board").get(id=task_id)
        except Task.DoesNotExist as exc:
            raise NotFoundError(f"Task with id '{task_id}' does not exist.") from exc

        if task.board.status == Board.STATUS_CLOSED:
            raise ConflictError("Cannot update task status on a CLOSED board.")

        task.status = status
        task.save(update_fields=["status"])
        return json.dumps({"id": task.id, "status": task.status})

    def list_boards(self, request: str) -> str:
        data = _parse_json(request)
        team_id = _require_str(data, "id")

        if not Team.objects.filter(id=team_id).exists():
            raise NotFoundError(f"Team with id '{team_id}' does not exist.")

        open_boards = Board.objects.filter(
            team_id=team_id, status=Board.STATUS_OPEN
        ).order_by("creation_time", "name")

        result = [{"id": b.id, "name": b.name} for b in open_boards]
        return json.dumps(result)

    def export_board(self, request: str) -> str:
        data = _parse_json(request)
        board_id = _require_str(data, "id")

        try:
            board = Board.objects.select_related("team", "team__admin").get(id=board_id)
        except Board.DoesNotExist as exc:
            raise NotFoundError(f"Board with id '{board_id}' does not exist.") from exc

        tasks = list(board.tasks.select_related("user").all().order_by("creation_time", "title"))
        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.status == Task.STATUS_COMPLETE)
        in_progress_tasks = sum(1 for t in tasks if t.status == Task.STATUS_IN_PROGRESS)
        open_tasks = sum(1 for t in tasks if t.status == Task.STATUS_OPEN)
        progress_pct = int((completed_tasks / total_tasks) * 100) if total_tasks else 0

        bar_width = 24
        filled = int((progress_pct / 100) * bar_width)
        progress_bar = f"[{'#' * filled}{'-' * (bar_width - filled)}] {progress_pct}% ({completed_tasks}/{total_tasks})"

        lines = [
            "=" * 78,
            f"PROJECT BOARD REPORT : {board.name.upper()}",
            "=" * 78,
            f"Board ID      : {board.id}",
            f"Team          : {board.team.name} (Admin: {board.team.admin.display_name})",
            f"Status        : {board.status}",
            f"Created At    : {board.creation_time}",
            f"Closed At     : {board.end_time or 'N/A'}",
            f"Description   : {board.description or 'No description provided'}",
            f"Completion    : {progress_bar}",
            f"Breakdown     : OPEN: {open_tasks} | IN_PROGRESS: {in_progress_tasks} | COMPLETE: {completed_tasks}",
            "-" * 78,
            "TASKS",
            "-" * 78,
        ]

        if not tasks:
            lines.append("  No tasks have been added to this board yet.")
        else:
            for idx, task in enumerate(tasks, start=1):
                badge = {
                    Task.STATUS_OPEN: "[ ] OPEN",
                    Task.STATUS_IN_PROGRESS: "[~] IN_PROGRESS",
                    Task.STATUS_COMPLETE: "[x] COMPLETE",
                }.get(task.status, task.status)

                lines.extend(
                    [
                        f"{idx:02d}. {task.title}  ({badge})",
                        f"    Task ID     : {task.id}",
                        f"    Assignee    : {task.user.display_name} (@{task.user.name})",
                        f"    Created At  : {task.creation_time}",
                        f"    Description : {task.description or 'N/A'}",
                        "",
                    ]
                )

        lines.append("=" * 78)

        safe_board_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", board.name).strip("_") or "board"
        file_name = f"{safe_board_name}_{board.id[:8]}.txt"
        out_path = Path(settings.OUT_DIR) / file_name
        out_path.write_text("\n".join(lines), encoding="utf-8")

        return json.dumps({"out_file": file_name})