from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import BASE_DIR, get_database_url


def _login(client, path, payload):
    res = client.post(path, json=payload)
    assert res.status_code == 200, res.text
    return res.json()


def test_relative_sqlite_database_url_is_stable_across_working_directories(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./mindbridge.sqlite3")
    monkeypatch.chdir(tmp_path)

    database_url = make_url(get_database_url())

    assert database_url.database is not None
    assert Path(database_url.database) == (BASE_DIR / "mindbridge.sqlite3").resolve()


def test_postgres_database_urls_use_installed_psycopg_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:password@db.example/mindbridge")

    assert get_database_url().startswith("postgresql+psycopg://")


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_four_portal_auth_and_approvals(client):
    # 1. Student registration + login via email AND USN
    reg = client.post(
        "/api/auth/student/register",
        json={
            "name": "Priya Menon",
            "usn": "1MB24CS099",
            "email": "priya@mindbridge.edu",
            "password": "Password123!",
            "department": "Computer Science",
            "year_of_study": 2,
            "semester": 4,
            "section": "B",
        },
    )
    assert reg.status_code == 201, reg.text
    stu_token = reg.json()["token"]
    assert reg.json()["user"]["profile"]["usn"] == "1MB24CS099"

    login_usn = _login(client, "/api/auth/student/login", {"identifier": "1MB24CS099", "password": "Password123!"})
    assert login_usn["user"]["email"] == "priya@mindbridge.edu"

    # 2. Counsellor registration requires admin approval
    c_reg = client.post(
        "/api/auth/counsellor/register",
        json={
            "name": "Dr. Kavita Iyer",
            "email": "kavita@mindbridge.edu",
            "password": "Password123!",
            "designation": "Counsellor",
            "department": "Wellness",
        },
    )
    assert c_reg.status_code == 201
    assert c_reg.json()["requires_approval"] is True

    # Cannot login while pending
    pending_login = client.post(
        "/api/auth/counsellor/login",
        json={"email": "kavita@mindbridge.edu", "password": "Password123!"},
    )
    assert pending_login.status_code == 403

    # 3. Coordinator registration requires admin approval
    co_reg = client.post(
        "/api/auth/coordinator/register",
        json={
            "name": "Rohan Das",
            "email": "rohan@mindbridge.edu",
            "password": "Password123!",
            "club_name": "Robotics & Wellness Lab",
            "club_category": "Technical",
            "department": "ECE",
        },
    )
    assert co_reg.status_code == 201
    assert co_reg.json()["requires_approval"] is True

    # 4. Admin login + approve counsellor and club
    admin_data = _login(client, "/api/auth/admin/login", {"email": "admin@mindbridge.edu", "password": "AdminTestPass!123"})
    admin_hdr = {"Authorization": f"Bearer {admin_data['token']}"}

    counsellors = client.get("/api/admin/counsellors", headers=admin_hdr).json()["counsellors"]
    kavita = next(c for c in counsellors if c["email"] == "kavita@mindbridge.edu")
    app_c = client.patch(f"/api/admin/counsellors/{kavita['id']}/approve", json={"approved": True}, headers=admin_hdr)
    assert app_c.status_code == 200

    clubs = client.get("/api/admin/clubs", headers=admin_hdr).json()["clubs"]
    robotics = next(c for c in clubs if c["name"] == "Robotics & Wellness Lab")
    app_club = client.patch(f"/api/admin/clubs/{robotics['id']}/approve", json={"approved": True}, headers=admin_hdr)
    assert app_club.status_code == 200

    # Now both can login
    c_login = _login(client, "/api/auth/counsellor/login", {"email": "kavita@mindbridge.edu", "password": "Password123!"})
    co_login = _login(client, "/api/auth/coordinator/login", {"email": "rohan@mindbridge.edu", "password": "Password123!"})

    # 5. Strict RBAC enforcement
    stu_hdr = {"Authorization": f"Bearer {stu_token}"}
    co_hdr = {"Authorization": f"Bearer {co_login['token']}"}
    c_hdr = {"Authorization": f"Bearer {c_login['token']}"}

    assert client.get("/api/admin/students", headers=stu_hdr).status_code == 403
    assert client.get("/api/checkins", headers=co_hdr).status_code == 403
    assert client.get("/api/appointments", headers=co_hdr).status_code == 403
    assert client.get("/api/counsellor/students", headers=stu_hdr).status_code == 403
    assert client.get("/api/coordinator/club", headers=c_hdr).status_code == 403
    assert client.get("/api/student/dashboard").status_code == 401
