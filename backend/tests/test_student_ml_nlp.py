def _student_headers(client):
    res = client.post("/api/auth/student/login", json={"identifier": "student@mindbridge.edu", "password": "Student@123"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _admin_headers(client):
    res = client.post("/api/auth/admin/login", json={"email": "admin@mindbridge.edu", "password": "AdminTestPass!123"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_checkin_reflections_nlp_and_progress(client):
    hdr = _student_headers(client)

    # Submit check-in
    ci = client.post(
        "/api/checkin",
        json={
            "cadence": "daily",
            "mood": 2,
            "mood_label": "Stressed",
            "academic_pressure": 5,
            "stress_level": 4,
            "sleep_quality": 2,
            "energy_level": 2,
            "study_life_balance": 2,
            "concentration": 2,
            "social_connection": 3,
            "overall_wellbeing": 2,
            "note": "Finals coming up next week",
        },
        headers=hdr,
    )
    assert ci.status_code == 200, ci.text
    assert ci.json()["support_level"] in {"Moderate", "High"}

    # Dashboard reflects real check-in
    dash = client.get("/api/student/dashboard", headers=hdr).json()
    assert dash["today_checked_in"] is True
    assert dash["stats"]["total_checkins"] >= 1

    # Analyze text + crisis safety + low confidence
    ana = client.post(
        "/api/analyze",
        json={"text": "I have so many assignments and exams. I feel overwhelmed and cannot concentrate."},
        headers=hdr,
    )
    assert ana.status_code == 200
    assert ana.json()["concern"] == "Academic pressure"
    assert ana.json()["crisis_detected"] is False

    crisis = client.post(
        "/api/analyze",
        json={"text": "I feel hopeless and want to hurt myself"},
        headers=hdr,
    )
    assert crisis.status_code == 200
    assert crisis.json()["crisis_detected"] is True
    numbers = {c["number"] for c in crisis.json()["safety_resources"]["contacts"]}
    assert "112" in numbers and "14416" in numbers

    # Reflections CRUD
    ref = client.post(
        "/api/student/reflections",
        json={"title": "Midterm week", "content": "Too many exams and poor sleep lately", "mood_tag": "Stressed"},
        headers=hdr,
    )
    assert ref.status_code == 201
    ref_id = ref.json()["reflection"]["id"]

    upd = client.put(f"/api/student/reflections/{ref_id}", json={"title": "Updated title"}, headers=hdr)
    assert upd.status_code == 200
    assert upd.json()["reflection"]["title"] == "Updated title"

    # Progress & Calendar
    prog = client.get("/api/student/progress?range=30d", headers=hdr)
    assert prog.status_code == 200
    assert prog.json()["summary"]["total_checkins"] >= 1
    assert len(prog.json()["calendar_days"]) >= 1

    # Support Journey recorded steps
    journey = client.get("/api/student/journey", headers=hdr).json()["events"]
    assert any(e["step_key"] == "identify" for e in journey)
    assert any(e["step_key"] == "understand" for e in journey)

    # Delete reflection
    assert client.delete(f"/api/student/reflections/{ref_id}", headers=hdr).status_code == 200


def test_ml_model_info_and_dataset_prediction(client):
    hdr = _student_headers(client)
    info = client.get("/api/ml/model-info").json()
    assert info["available"] is True
    assert info["dataset_inspection"]["rows"] == 27901
    assert len(info["models"]) == 2

    pred = client.post(
        "/api/ml/predict-dataset-profile",
        json={
            "age": 20,
            "gender": "Female",
            "academic_pressure": 5,
            "cgpa": 8.1,
            "study_satisfaction": 2,
            "sleep_duration": "Less than 5 hours",
            "dietary_habits": "Moderate",
            "degree": "B.Tech",
            "suicidal_thoughts": "No",
            "work_study_hours": 10,
            "financial_stress": 4,
            "family_history": "No",
        },
        headers=hdr,
    )
    assert pred.status_code == 200, pred.text
    body = pred.json()
    assert body["prediction_source"] == "dataset_ml"
    assert body["support_need_tier"] in {"Low", "Moderate", "High"}


def test_anonymous_pulse_privacy_threshold(client):
    stu_hdr = _student_headers(client)
    adm_hdr = _admin_headers(client)
    survey = client.get("/api/surveys/active", headers=stu_hdr).json()["survey"]
    assert survey is not None

    # Submit 3 responses (< min_group_size=5 -> must be suppressed)
    for _ in range(3):
        r = client.post(
            f"/api/surveys/{survey['id']}/respond",
            json={
                "academic_pressure_rating": 4,
                "campus_environment_rating": 4,
                "support_availability_rating": 3,
                "needs_academic_mentoring": True,
                "interested_in_peer_support": True,
                "participates_in_campus_activities": True,
                "most_needed_resource": "Academic mentoring",
            },
            headers=stu_hdr,
        )
        assert r.status_code == 201

    suppressed = client.get("/api/admin/surveys/insights", headers=adm_hdr).json()
    assert suppressed["suppressed"] is True

    # Submit 2 more -> total 5 -> unlocked
    for _ in range(2):
        client.post(
            f"/api/surveys/{survey['id']}/respond",
            json={
                "academic_pressure_rating": 5,
                "campus_environment_rating": 3,
                "support_availability_rating": 4,
                "needs_academic_mentoring": True,
                "interested_in_peer_support": False,
                "participates_in_campus_activities": True,
                "most_needed_resource": "Peer support",
            },
            headers=stu_hdr,
        )

    unlocked = client.get("/api/admin/surveys/insights", headers=adm_hdr).json()
    assert unlocked["suppressed"] is False
    assert unlocked["response_count"] == 5
