import os
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_mindbridge.sqlite3"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("MINDBRIDGE_ADMIN_EMAIL", "admin@mindbridge.edu")
    monkeypatch.setenv("MINDBRIDGE_ADMIN_PASSWORD", "AdminTestPass!123")
    monkeypatch.setenv("MINDBRIDGE_TOKEN_SECRET", "test-secret-key-for-mindbridge-tests-only")

    from app.database import initialize_database, reconfigure_engine
    reconfigure_engine(f"sqlite:///{db_file.as_posix()}")
    initialize_database(seed=True)

    from app.main import app
    with TestClient(app) as test_client:
        yield test_client
