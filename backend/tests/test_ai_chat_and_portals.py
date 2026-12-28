from datetime import date, timedelta


def _login(client, path, payload):
    r = client.post(path, json=payload)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_ai_chat_lifecycle_safety_and_privacy(client, monkeypatch):
    stu_hdr = _login(client, "/api/auth/student/login", {"identifier": "student@mindbridge.edu", "password": "Student@123"})
    c_hdr = _login(client, "/api/auth/counsellor/login", {"email": "dr.meera@mindbridge.edu", "password": "Counsellor@123"})

    # 1. Unconfigured AI provider reports configured=False and 503 on message without fake response
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("AI_API_KEY", raising=False)

    status = client.get("/api/chat/status", headers=stu_hdr)
    assert status.status_code == 200
    assert status.json()["configured"] is False

    conv = client.post("/api/chat/conversations", json={"title": "New conversation"}, headers=stu_hdr)
    assert conv.status_code == 201
    conv_id = conv.json()["conversation"]["id"]

    # Crisis message while AI is unconfigured -> 503 + safety resources preserved
    crisis_unconf = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"content": "I feel hopeless and want to hurt myself"},
        headers=stu_hdr,
    )
    assert crisis_unconf.status_code == 503
    assert crisis_unconf.json()["service_unavailable"] is True
    assert crisis_unconf.json()["crisis_detected"] is True
    assert any(c["number"] == "14416" for c in crisis_unconf.json()["safety_resources"]["contacts"])

    # 2. Configured provider (Gemini) with mocked HTTP transport -> real integration path
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    class FakeResp:
        status_code = 200

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "I hear how stressful exams feel. Let's break today into two short 25-minute study blocks."}
                            ]
                        }
                    }
                ]
            }

    class FakeHttpxClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            # Ensure PII like student email is NOT sent to external AI
            payload_str = str(kwargs.get("json", ""))
            assert "student@mindbridge.edu" not in payload_str
            return FakeResp()

    import app.services.ai_chat as ai_chat_mod
    monkeypatch.setattr(ai_chat_mod.httpx, "Client", FakeHttpxClient)

    msg_res = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"content": "How can I manage exam pressure?"},
        headers=stu_hdr,
    )
    assert msg_res.status_code == 200, msg_res.text
    assert "25-minute" in msg_res.json()["assistant_message"]["content"]

    # 3. Privacy: non-students cannot access chat endpoints
    assert client.get("/api/chat/conversations", headers=c_hdr).status_code == 403

    # Clear and delete conversation
    assert client.delete(f"/api/chat/conversations/{conv_id}/messages", headers=stu_hdr).status_code == 200
    assert client.delete(f"/api/chat/conversations/{conv_id}", headers=stu_hdr).status_code == 200


def test_counsellor_notes_plans_slots_and_checkin_crud(client):
    stu_hdr = _login(client, "/api/auth/student/login", {"identifier": "student@mindbridge.edu", "password": "Student@123"})
    c_hdr = _login(client, "/api/auth/counsellor/login", {"email": "dr.meera@mindbridge.edu", "password": "Counsellor@123"})
    adm_hdr = _login(client, "/api/auth/admin/login", {"email": "admin@mindbridge.edu", "password": "AdminTestPass!123"})

    # Check-in create, edit, delete for Mood Calendar
    ci = client.post(
        "/api/checkin",
        json={"cadence": "daily", "mood": 3, "mood_label": "Okay", "academic_pressure": 3, "note": "Initial"},
        headers=stu_hdr,
    )
    assert ci.status_code == 200
    ci_id = ci.json()["id"]

    upd_ci = client.put(f"/api/checkins/{ci_id}", json={"mood_label": "Peaceful", "mood_score": 4, "note": "Updated"}, headers=stu_hdr)
    assert upd_ci.status_code == 200
    assert upd_ci.json()["checkin"]["mood"] == "Peaceful"

    # Counsellor confidential notes CRUD
    students = client.get("/api/counsellor/students", headers=c_hdr).json()["students"]
    stu_id = students[0]["id"]

    note = client.post(
        "/api/counsellor/notes",
        json={"student_id": stu_id, "title": "Intake summary", "content": "Private professional observation"},
        headers=c_hdr,
    )
    assert note.status_code == 201
    note_id = note.json()["id"]
    assert client.get("/api/counsellor/notes", headers=stu_hdr).status_code == 403
    assert client.get("/api/counsellor/notes", headers=adm_hdr).status_code == 403

    assert client.put(f"/api/counsellor/notes/{note_id}", json={"content": "Updated private note"}, headers=c_hdr).status_code == 200
    assert client.delete(f"/api/counsellor/notes/{note_id}", headers=c_hdr).status_code == 200

    # Counsellor slots endpoint
    counsellors = client.get("/api/counsellors", headers=stu_hdr).json()["counsellors"]
    meera_id = next(c["id"] for c in counsellors if c["email"] == "dr.meera@mindbridge.edu")
    next_monday = date.today() + timedelta(days=(7 - date.today().weekday()) % 7 or 7)
    slots_res = client.get(f"/api/counsellors/{meera_id}/slots?date_str={next_monday.isoformat()}", headers=stu_hdr)
    assert slots_res.status_code == 200
    assert len(slots_res.json()["available_slots"]) >= 1

    # Delete check-in
    assert client.delete(f"/api/checkins/{ci_id}", headers=stu_hdr).status_code == 200


def test_admin_filters_recommended_actions_and_super_admin_invites(client, monkeypatch):
    adm_hdr = _login(client, "/api/auth/admin/login", {"email": "admin@mindbridge.edu", "password": "AdminTestPass!123"})
    co_hdr = _login(client, "/api/auth/coordinator/login", {"email": "coordinator@mindbridge.edu", "password": "Coordinator@123"})
    stu_hdr = _login(client, "/api/auth/student/login", {"identifier": "student@mindbridge.edu", "password": "Student@123"})

    # Admin dashboard with filters
    dash = client.get("/api/admin/dashboard?time_filter=last_4_weeks&concern_filter=all", headers=adm_hdr)
    assert dash.status_code == 200
    insights = dash.json()["insights"]
    assert "sample_size" in insights
    assert "recommended_actions" in insights
    assert len(insights["recommended_actions"]) >= 1

    # Resource update
    resources = client.get("/api/admin/resources", headers=adm_hdr).json()["resources"]
    res_id = resources[0]["id"]
    upd_res = client.put(f"/api/admin/resources/{res_id}", json={"duration": "4 min"}, headers=adm_hdr)
    assert upd_res.status_code == 200

    # Super admin invitation flow
    inv = client.post(
        "/api/admin/invitations",
        json={"email": "newadmin@mindbridge.edu", "role": "admin"},
        headers=adm_hdr,
    )
    assert inv.status_code == 201
    token = inv.json()["invite_token"]
    accept = client.post(
        "/api/auth/admin/accept-invite",
        json={"token": token, "name": "Invited Admin", "password": "StrongAdminPass!99"},
    )
    assert accept.status_code == 201
    assert accept.json()["user"]["role"] == "admin"

    # Coordinator event attendance & deletion
    ev_date = (date.today() + timedelta(days=4)).isoformat()
    ev = client.post(
        "/api/coordinator/events",
        json={
            "title": "Attendance Test Event",
            "category": "Technical",
            "event_date": ev_date,
            "venue": "Auditorium",
            "capacity": 20,
        },
        headers=co_hdr,
    )
    assert ev.status_code == 201
    ev_id = ev.json()["id"]
    assert client.post(f"/api/events/{ev_id}/register", headers=stu_hdr).status_code == 200
    regs = client.get(f"/api/coordinator/registrations?event_id={ev_id}", headers=co_hdr).json()["registrations"]
    assert len(regs) == 1
    att = client.patch(f"/api/coordinator/registrations/{regs[0]['id']}", json={"status": "attended"}, headers=co_hdr)
    assert att.status_code == 200
    assert att.json()["status"] == "attended"
    part = client.get("/api/coordinator/participation", headers=co_hdr)
    assert part.status_code == 200
    assert part.json()["summary"]["total_attended"] >= 1
    assert client.delete(f"/api/coordinator/events/{ev_id}", headers=co_hdr).status_code == 200


def test_initial_super_admin_setup_when_no_admin_exists(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.database import initialize_database, reconfigure_engine
    from app.main import app

    db_file = tmp_path / "fresh_setup.sqlite3"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.delenv("MINDBRIDGE_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("MINDBRIDGE_ADMIN_PASSWORD", raising=False)
    reconfigure_engine(f"sqlite:///{db_file.as_posix()}")
    initialize_database(seed=False)

    with TestClient(app) as c:
        st = c.get("/api/auth/admin/setup-status").json()
        assert st["initial_setup_available"] is True
        created = c.post(
            "/api/auth/admin/setup",
            json={"name": "Root Super Admin", "email": "root@mindbridge.edu", "password": "VerySecureRootPass!123"},
        )
        assert created.status_code == 201
        assert created.json()["user"]["role"] == "super_admin"
        # Second attempt is blocked
        blocked = c.post(
            "/api/auth/admin/setup",
            json={"name": "Rogue", "email": "rogue@mindbridge.edu", "password": "VerySecureRootPass!123"},
        )
        assert blocked.status_code == 403
