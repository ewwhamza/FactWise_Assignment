# Team Project Planner

A Django-backed project planning tool implementing user management, team organization, project boards, task lifecycle tracking, and formatted board exports.

---

## Overview & Key Features

- **User Management (`UserImpl`):** Create users with unique usernames, update display names (with immutable usernames), inspect user profiles, and query team memberships.
- **Team Management (`TeamImpl`):** Create teams with an assigned admin, update team metadata, manage member rosters (capped at 50 users per team), and list team members.
- **Project Boards & Tasks (`ProjectBoardImpl`):** Create team-scoped boards with unique names per team, assign tasks to team members on open boards, track status transitions (`OPEN` -> `IN_PROGRESS` -> `COMPLETE`), enforce completion checks before closing boards, and export formatted `.txt` progress reports into `out/`.
- **Dual Invocation Support:** Use directly via Python service classes (`UserImpl`, `TeamImpl`, `ProjectBoardImpl`) or over HTTP via Django REST endpoints under `/api/`.

---

## Architecture & Design Decisions

1. **Clean Separation Between Contracts, Services, and HTTP Views**
   - The original abstract base classes (`user_base.py`, `team_base.py`, `project_board_base.py`) remain unmodified as strict interface contracts.
   - `planner/services.py` implements concrete subclasses (`UserImpl`, `TeamImpl`, `ProjectBoardImpl`) accepting and returning JSON strings.
   - `planner/views.py` and `planner/urls.py` expose every service method as a JSON HTTP endpoint without duplicating business logic.

2. **Seamless Standalone & Server Execution**
   - `planner/__init__.py` guards against re-entrant app loading (`if not apps.ready and not apps.loading:`) and automatically initializes `django.setup()` plus SQLite schema synchronization if the classes are imported directly in an evaluation script without `manage.py`.

3. **Local Persistence (`db/`)**
   - Backed by Django ORM and SQLite stored at `db/planner.sqlite3`.
   - Uses relational foreign keys, `ManyToManyField` memberships, atomic transactions, and database-level `UniqueConstraint` rules (`(team, name)` on boards and `(board, title)` on tasks) to ensure data integrity while isolating all persisted state inside `db/`.

4. **Structured Exception Hierarchy**
   - Custom exceptions in `planner/exceptions.py` (`ValidationError`, `NotFoundError`, `ConflictError`) inherit from standard Python `ValueError` and `LookupError`. Callers testing for standard Python exceptions or custom domain exceptions are both handled, while HTTP views map them to `400`, `404`, and `409` JSON responses.

---

## Assumptions & Edge-Case Handling

- **`add_task` Board Identifier:** While `ProjectBoardBase.add_task` omits `"board_id"` from its docstring example dictionary, its constraints require unique task titles per board and restrict tasks to `OPEN` boards. `add_task` requires `"board_id"` in the request payload.
- **Task Assignee Validation:** Tasks can only be assigned to users who are active members of the board's owning team.
- **Team Admin Roster & Removal:** Creating a team automatically adds the `admin` user to the team's member list (counting toward the 50-user limit). The active admin cannot be removed via `remove_users_from_team` unless admin ownership is transferred first via `update_team`.
- **`describe_user` Key Compatibility:** The `UserBase.describe_user` docstring specifies `"description"` instead of `"display_name"`. The response includes both `"display_name"` and `"description"` populated with the user's display name for compatibility.
- **Default Timestamps:** If `creation_time` is omitted in `create_board` or `add_task`, the current UTC timestamp (`YYYY-MM-DD HH:MM:SS`) is generated automatically.
- **Closed Board Immutability:** Once a board is marked `CLOSED`, new tasks cannot be added and existing task statuses cannot be modified.

---

## Project Structure

```text
factwise-python/
├── db/                          # Local SQLite database directory (excluded from submission)
├── out/                         # Exported board .txt reports
├── planner_project/             # Django project settings, URLs, and WSGI config
├── planner/                     # Core Django app
│   ├── __init__.py              # Auto-bootstraps Django for direct class imports
│   ├── apps.py                  # App configuration
│   ├── exceptions.py            # ValidationError, NotFoundError, ConflictError
│   ├── models.py                # User, Team, Board, and Task ORM models
│   ├── services.py              # UserImpl, TeamImpl, ProjectBoardImpl
│   ├── urls.py                  # API route definitions
│   └── views.py                 # HTTP JSON views wrapping service methods
├── manage.py                    # Django CLI entry point
├── project_board_base.py        # Base abstract class for boards & tasks
├── team_base.py                 # Base abstract class for teams
├── user_base.py                 # Base abstract class for users
├── test_planner.py              # Automated unit and HTTP endpoint tests
├── ProblemStatement.md          # Task specification
├── requirements.txt             # Python dependencies
└── README.md                    # Project documentation
```

---

## Setup & Running Locally

### 1. Create Virtual Environment & Install Dependencies
```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

### 2. Initialize Database & Run Tests
```bash
python manage.py migrate --run-syncdb
python manage.py test
```

### 3. Start the Django Development Server
```bash
python manage.py runserver
```
The API will be available at `[http://127.0.0.1:8000/api/](http://127.0.0.1:8000/api/)`.

---

## API Endpoints Reference

| Domain | Method | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| **Users** | `POST` | `/api/users/create/` | Create a new user |
| **Users** | `GET` | `/api/users/list/` | List all registered users |
| **Users** | `POST` / `GET` | `/api/users/describe/` | Get details for a specific user |
| **Users** | `PUT` / `POST` | `/api/users/update/` | Update a user's display name |
| **Users** | `POST` / `GET` | `/api/users/teams/` | List teams a user belongs to |
| **Teams** | `POST` | `/api/teams/create/` | Create a new team with an admin |
| **Teams** | `GET` | `/api/teams/list/` | List all teams |
| **Teams** | `POST` / `GET` | `/api/teams/describe/` | Get details for a specific team |
| **Teams** | `PUT` / `POST` | `/api/teams/update/` | Update team name, description, or admin |
| **Teams** | `POST` | `/api/teams/users/add/` | Add users to a team (max 50 total) |
| **Teams** | `POST` | `/api/teams/users/remove/` | Remove users from a team |
| **Teams** | `POST` / `GET` | `/api/teams/users/list/` | List all members of a team |
| **Boards** | `POST` | `/api/boards/create/` | Create an open board for a team |
| **Boards** | `POST` | `/api/boards/close/` | Close a board (requires all tasks `COMPLETE`) |
| **Boards** | `POST` / `GET` | `/api/boards/list/` | List all `OPEN` boards for a team |
| **Boards** | `POST` | `/api/boards/export/` | Export a formatted board report to `out/` |
| **Tasks** | `POST` | `/api/tasks/add/` | Add a task to an `OPEN` board |
| **Tasks** | `PUT` / `POST` | `/api/tasks/status/` | Update task status (`OPEN`, `IN_PROGRESS`, `COMPLETE`) |

---

## Direct Python Usage Example

```python
import json
from planner.services import UserImpl, TeamImpl, ProjectBoardImpl

user_api = UserImpl()
team_api = TeamImpl()
board_api = ProjectBoardImpl()

# Create user, team, board, and task
u_id = json.loads(user_api.create_user(json.dumps({"name": "hamza", "display_name": "Hamza"})))["id"]
t_id = json.loads(team_api.create_team(json.dumps({"name": "Core Dev", "description": "Backend team", "admin": u_id})))["id"]
b_id = json.loads(board_api.create_board(json.dumps({"name": "Sprint 1", "description": "MVP release", "team_id": t_id})))["id"]
task_id = json.loads(board_api.add_task(json.dumps({
    "board_id": b_id,
    "title": "Setup API",
    "description": "Build endpoints",
    "user_id": u_id
})))["id"]

# Complete task, export report, and close board
board_api.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))
print(board_api.export_board(json.dumps({"id": b_id})))
board_api.close_board(json.dumps({"id": b_id}))
```

---

## Sample Exported Board Report (`out/`)

```text
==============================================================================
PROJECT BOARD REPORT : SPRINT 1
==============================================================================
Board ID      : 9d0dec6c-5af5-4ac3-b39a-372892a9adf0
Team          : Core Dev (Admin: Hamza)
Status        : OPEN
Created At    : 2026-12-09 10:23:08
Closed At     : N/A
Description   : MVP release
Completion    : [########################] 100% (1/1)
Breakdown     : OPEN: 0 | IN_PROGRESS: 0 | COMPLETE: 1
------------------------------------------------------------------------------
TASKS
------------------------------------------------------------------------------
01. Setup API  ([x] COMPLETE)
    Task ID     : 912097a6-4f8b-49a5-bc58-7621b45e5e03
    Assignee    : Alex (@alex)
    Created At  : 2026-12-09 10:23:08
    Description : Build endpoints

==============================================================================
```