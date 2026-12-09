from django.urls import path
from planner import views

urlpatterns = [
    # Users
    path("users/create/", views.create_user_view, name="create_user"),
    path("users/list/", views.list_users_view, name="list_users"),
    path("users/describe/", views.describe_user_view, name="describe_user"),
    path("users/update/", views.update_user_view, name="update_user"),
    path("users/teams/", views.get_user_teams_view, name="get_user_teams"),
    # Teams
    path("teams/create/", views.create_team_view, name="create_team"),
    path("teams/list/", views.list_teams_view, name="list_teams"),
    path("teams/describe/", views.describe_team_view, name="describe_team"),
    path("teams/update/", views.update_team_view, name="update_team"),
    path("teams/users/add/", views.add_users_to_team_view, name="add_users_to_team"),
    path("teams/users/remove/", views.remove_users_from_team_view, name="remove_users_from_team"),
    path("teams/users/list/", views.list_team_users_view, name="list_team_users"),
    # Boards & Tasks
    path("boards/create/", views.create_board_view, name="create_board"),
    path("boards/close/", views.close_board_view, name="close_board"),
    path("boards/list/", views.list_boards_view, name="list_boards"),
    path("boards/export/", views.export_board_view, name="export_board"),
    path("tasks/add/", views.add_task_view, name="add_task"),
    path("tasks/status/", views.update_task_status_view, name="update_task_status"),
]