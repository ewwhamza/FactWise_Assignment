import os
import django
from django.apps import apps
from django.core.management import call_command

if not apps.ready and not apps.loading:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "planner_project.settings")
    django.setup()
    try:
        from django.db import connection
        existing_tables = connection.introspection.table_names()
        if "planner_user" not in existing_tables:
            call_command("migrate", "--run-syncdb", verbosity=0)
    except Exception:
        pass