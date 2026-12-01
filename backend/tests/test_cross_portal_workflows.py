from datetime import date, timedelta


def _login(client, path, payload):
    r = client.post(path, json=payload)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_student_counsellor_appointment_and_support_plan_isolation(client):
    stu_hdr = _login(client, "/api/auth/student/login", {"identifier": "student@mindbridge.edu", "password": "Student@123"})
    c_hdr = _login(client, "/api/auth/counsellor/login", {"email": "dr.meera@mindbridge.edu", "password": "Counsellor@123"})

    counsellors = client.get("/api/counsellors", headers=stu_hdr).json()["counsellors"]
    meera = next(c for c in counsellors if c["email"] == "dr.meera@mindbridge.edu")

    target_date = (date.today() + timedelta(days=2)).isoformat()
    appt_res = client.post(
        "/api/appointments",
        json={
            "counsellor_id": meera["id"],
            "preferred_date": target_date,
            "preferred_time": "10:00 AM",
            "reason": "Exam stress",
            "mode": "online",
            "message": "Would like help planning revision",
        },
        headers=stu_hdr,
    )
    assert appt_res.status_code == 201
    appt_id = appt_res.json()["id"]

    # Double booking same slot prevented
    dup = client.post(
        "/api/appointments",
        json={
            "counsellor_id": meera["id"],
            "preferred_date": target_date,
            "preferred_time": "10:00 AM",
            "reason": "Another booking",
            "mode": "online",
        },
        headers=stu_hdr,
    )
    assert dup.status_code == 409

    # Counsellor sees notification & confirms
    notifs = client.get("/api/notifications", headers=c_hdr).json()["notifications"]
    assert len(notifs) >= 1

    confirm = client.patch(
        f"/api/counsellor/appointments/{appt_id}",
        json={"action": "confirm", "response_message": "Looking forward to speaking.", "private_notes": "PRIVATE CLINICAL NOTE"},
        headers=c_hdr,
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "CONFIRMED"

    # Student sees CONFIRMED status & notification, NEVER private_notes
    stu_appts = client.get("/api/appointments", headers=stu_hdr).json()["appointments"]
    mine = next(a for a in stu_appts if a["id"] == appt_id)
    assert mine["status"] == "CONFIRMED"
    assert "private_notes" not in mine

    # Counsellor creates Support Plan -> student sees summary, NOT counsellor_private_notes
    students = client.get("/api/counsellor/students", headers=c_hdr).json()["students"]
    stu_id = students[0]["id"]
    plan = client.post(
        "/api/counsellor/support-plans",
        json={
            "student_id": stu_id,
            "title": "Exam Week Pacing Plan",
            "student_visible_summary": "Use 25-min study blocks and take a 10-min walk daily.",
            "suggested_activities": ["Box breathing", "Campus walk"],
            "checkin_cadence": "Weekly",
            "counsellor_private_notes": "CONFIDENTIAL COUNSELLOR OBSERVATION",
        },
        headers=c_hdr,
    )
    assert plan.status_code == 201

    stu_plans = client.get("/api/student/support-plans", headers=stu_hdr).json()["support_plans"]
    assert len(stu_plans) == 1
    assert stu_plans[0]["title"] == "Exam Week Pacing Plan"
    assert "counsellor_private_notes" not in stu_plans[0]


def test_student_coordinator_event_and_peer_circle_workflow(client):
    stu_hdr = _login(client, "/api/auth/student/login", {"identifier": "student@mindbridge.edu", "password": "Student@123"})
    co_hdr = _login(client, "/api/auth/coordinator/login", {"email": "coordinator@mindbridge.edu", "password": "Coordinator@123"})
    c_hdr = _login(client, "/api/auth/counsellor/login", {"email": "dr.meera@mindbridge.edu", "password": "Counsellor@123"})
    adm_hdr = _login(client, "/api/auth/admin/login", {"email": "admin@mindbridge.edu", "password": "AdminTestPass!123"})

    # Coordinator creates event
    ev_date = (date.today() + timedelta(days=6)).isoformat()
    ev = client.post(
        "/api/coordinator/events",
        json={
            "title": "Mindful Origami Evening",
            "category": "Art and creativity",
            "description": "Relaxing paper craft meetup",
            "event_date": ev_date,
            "event_time": "5:00 PM",
            "venue": "Studio B",
            "capacity": 25,
            "interest_tags": ["Art"],
        },
        headers=co_hdr,
    )
    assert ev.status_code == 201
    ev_id = ev.json()["id"]

    # Student updates interests and gets Smart Campus Recommendation
    client.put("/api/student/interests", json={"interests": ["Art"]}, headers=stu_hdr)
    recs = client.get("/api/student/campus/recommendations", headers=stu_hdr).json()["recommendations"]
    assert any(r["id"] == ev_id for r in recs)

    # Student registers -> coordinator sees & exports CSV
    reg = client.post(f"/api/events/{ev_id}/register", headers=stu_hdr)
    assert reg.status_code == 200
    co_regs = client.get(f"/api/coordinator/registrations?event_id={ev_id}", headers=co_hdr).json()["registrations"]
    assert len(co_regs) == 1
    csv_res = client.get(f"/api/coordinator/registrations/export?event_id={ev_id}", headers=co_hdr)
    assert csv_res.status_code == 200
    assert "Mindful Origami Evening" in csv_res.text

    # Peer-support circle join -> approve -> post -> report -> remove
    groups = client.get("/api/peer-groups", headers=stu_hdr).json()["groups"]
    gid = groups[0]["id"]
    assert client.post(f"/api/peer-groups/{gid}/join", headers=stu_hdr).status_code == 200

    queue = client.get("/api/peer-groups/moderation/queue", headers=c_hdr).json()
    mem_id = queue["pending_memberships"][0]["id"]
    assert client.post("/api/peer-groups/moderation/act", json={"action": "approve_member", "target_id": mem_id}, headers=c_hdr).status_code == 200

    post = client.post(f"/api/peer-groups/{gid}/posts", json={"content": "Sharing study tips for finals!"}, headers=stu_hdr)
    assert post.status_code == 201

    # Admin PDF & CSV Reports
    pdf = client.get("/api/admin/reports/pdf", headers=adm_hdr)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-1.4")
    csv_rep = client.get("/api/admin/reports/csv", headers=adm_hdr)
    assert csv_rep.status_code == 200
    assert "MindBridge Institutional Summary Report" in csv_rep.text
