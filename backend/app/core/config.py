import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

BASE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BASE_DIR.parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(REPO_ROOT / ".env")


def get_database_url() -> str:
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        if env_url.startswith("postgres://"):
            env_url = env_url.replace("postgres://", "postgresql+psycopg://", 1)
        elif env_url.startswith("postgresql://"):
            env_url = env_url.replace("postgresql://", "postgresql+psycopg://", 1)
        parsed_url = make_url(env_url)
        database = parsed_url.database
        if parsed_url.get_backend_name() == "sqlite" and database and database != ":memory:":
            db_path = Path(database)
            if not db_path.is_absolute():
                parsed_url = parsed_url.set(database=str((BASE_DIR / db_path).resolve()))
                return parsed_url.render_as_string(hide_password=False)
        return env_url
    db_path = os.environ.get(
        "MINDBRIDGE_DB_PATH",
        str((BASE_DIR / "mindbridge.sqlite3").resolve()),
    )
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    return f"sqlite:///{Path(db_path).as_posix()}"


def get_cors_origins() -> list[str]:
    raw = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
    )
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:5173"]


def get_min_analytics_group_size() -> int:
    try:
        return max(3, int(os.environ.get("MIN_ANALYTICS_GROUP_SIZE", "5")))
    except ValueError:
        return 5


class Settings:
    PROJECT_NAME: str = "MindBridge API"
    VERSION: str = "2.0.0"
    TOKEN_LIFETIME_SECONDS: int = 12 * 60 * 60
    UPLOAD_DIR: Path = BASE_DIR / "uploads"

    @property
    def database_url(self) -> str:
        return get_database_url()

    @property
    def cors_origins(self) -> list[str]:
        return get_cors_origins()

    @property
    def admin_email(self) -> str:
        return os.environ.get("MINDBRIDGE_ADMIN_EMAIL", "").strip().lower()

    @property
    def admin_password(self) -> str:
        return os.environ.get("MINDBRIDGE_ADMIN_PASSWORD", "")

    @property
    def min_group_size(self) -> int:
        return get_min_analytics_group_size()

    @property
    def ai_provider(self) -> str:
        return os.environ.get("AI_PROVIDER", "auto").strip().lower()

    @property
    def ai_model(self) -> str:
        return os.environ.get("AI_MODEL", "").strip()

    @property
    def gemini_model(self) -> str:
        return os.environ.get("GEMINI_MODEL", "").strip()

    @property
    def openai_model(self) -> str:
        return os.environ.get("OPENAI_MODEL", "").strip()

    @property
    def gemini_api_key(self) -> str:
        return os.environ.get("GEMINI_API_KEY", "").strip()

    @property
    def openai_api_key(self) -> str:
        return os.environ.get("OPENAI_API_KEY", "").strip()

    @property
    def ai_api_key(self) -> str:
        return os.environ.get("AI_API_KEY", "").strip()

    @property
    def ai_base_url(self) -> str:
        return os.environ.get("AI_BASE_URL", "").strip()

    @property
    def ai_timeout_seconds(self) -> float:
        try:
            return max(5.0, float(os.environ.get("AI_TIMEOUT_SECONDS", "25")))
        except ValueError:
            return 25.0


settings = Settings()
