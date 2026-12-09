import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Ensure persistence and output directories exist
DB_DIR = BASE_DIR / "db"
OUT_DIR = BASE_DIR / "out"
DB_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

SECRET_KEY = "factwise-local-dev-secret-key"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "planner",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "planner_project.urls"
WSGI_APPLICATION = "planner_project.wsgi.application"

# Local file persistence strictly inside the db/ directory
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DB_DIR / "planner.sqlite3",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"