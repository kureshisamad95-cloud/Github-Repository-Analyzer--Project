"""Application configuration sourced from environment variables."""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
API_BASE_URL = "https://api.github.com"
API_TIMEOUT = 10
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "local-development-key-change-me")
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() in ("1", "true", "yes")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "900"))
DATABASE_PATH = os.getenv(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "database", "repository_cache.sqlite3"),
)
