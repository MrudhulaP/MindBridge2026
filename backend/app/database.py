import os
import secrets
from contextlib import contextmanager
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def _make_engine(url: str):
    connect_args = {"check_same_thread": False, "timeout": 15} if url.startswith("sqlite") else {}
    eng = create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure_engine(database_url: str | None = None):
    """Rebind engine/SessionLocal (useful for isolated tests)."""
    global engine, SessionLocal
    url = database_url or settings.database_url
    engine.dispose()
    engine = _make_engine(url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _ensure_legacy_columns():
    """Non-destructively add new columns if an older SQLite DB already exists."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "appointments" in tables:
        cols = {c["name"] for c in inspector.get_columns("appointments")}
        alter_stmts = []
        if "counsellor_user_id" not in cols:
            alter_stmts.append("ALTER TABLE appointments ADD COLUMN counsellor_user_id VARCHAR(36)")
        if "reason" not in cols:
            alter_stmts.append("ALTER TABLE appointments ADD COLUMN reason VARCHAR(120) DEFAULT 'General Counselling'")
        if "mode" not in cols:
            alter_stmts.append("ALTER TABLE appointments ADD COLUMN mode VARCHAR(20) DEFAULT 'in-person'")
        if "counsellor_response" not in cols:
            alter_stmts.append("ALTER TABLE appointments ADD COLUMN counsellor_response TEXT DEFAULT ''")
        if "private_notes" not in cols:
            alter_stmts.append("ALTER TABLE appointments ADD COLUMN private_notes TEXT DEFAULT ''")
        if alter_stmts:
            with engine.begin() as conn:
                for stmt in alter_stmts:
                    conn.execute(text(stmt))
    if "support_plans" in tables:
        sp_cols = {c["name"] for c in inspector.get_columns("support_plans")}
        sp_alters = []
        if "goals_json" not in sp_cols:
            sp_alters.append("ALTER TABLE support_plans ADD COLUMN goals_json TEXT DEFAULT '[]'")
        if "outcome_notes" not in sp_cols:
            sp_alters.append("ALTER TABLE support_plans ADD COLUMN outcome_notes TEXT DEFAULT ''")
        if sp_alters:
            with engine.begin() as conn:
                for stmt in sp_alters:
                    conn.execute(text(stmt))


def initialize_database(seed: bool = True):
    import app.models  # noqa: F401 - register all SQLAlchemy models
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    _ensure_legacy_columns()

    from app.models.system import AppConfig
    with session_scope() as db:
        existing = db.get(AppConfig, "token_secret")
        if existing is None:
            db.add(AppConfig(key="token_secret", value=secrets.token_urlsafe(48)))

    if seed:
        from app.db_seed import seed_defaults
        seed_defaults()


def token_secret() -> str:
    env_secret = os.environ.get("MINDBRIDGE_TOKEN_SECRET", "").strip()
    if env_secret:
        return env_secret
    from app.models.system import AppConfig
    with session_scope() as db:
        row = db.get(AppConfig, "token_secret")
        if row is None:
            row = AppConfig(key="token_secret", value=secrets.token_urlsafe(48))
            db.add(row)
            db.flush()
        return row.value
