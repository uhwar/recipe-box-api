"""Application configuration, all values overridable by environment."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("DB_PATH", PROJECT_ROOT / "recipes.db"))

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
TOKEN_TTL_HOURS = float(os.getenv("TOKEN_TTL_HOURS", "1"))


class Config:
    SECRET_KEY = JWT_SECRET

    # Absolute path so Flask-SQLAlchemy does not reroute it to instance/
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or f"sqlite:///{DB_PATH}"

    # Flask-Caching: in-process cache, 60 s freshness window
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 60

    # Flask-Limiter: in-process counters, fine for a single-process dev server
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True
