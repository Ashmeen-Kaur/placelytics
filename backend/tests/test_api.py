from datetime import date

from tests.conftest import PW, auth


# ---------------- authentication ----------------
def test_login_success_and_me(client, db):
    r = client.post("/api/auth/login", json={"email": "tpo@test.dev", "password": PW})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["user"]["role"] == "TPO"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "tpo@test.dev"


def test_login_failure_and_missing_token(client, db):
    assert client.post("/api/auth/login", json={"email": "tpo@test.dev", "password": "wrong"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/students").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


# ---------------- authorization ----------------
def test_student_can_only_read_own_record(client, db):
    h = auth(client, "sa")
    assert client.get(f"/api/students/{db['a']}", headers=h).status_code == 200
    assert client.get(f"/api/students/{db['b']}", headers=h).status_code == 403
    assert client.get(f"/api/readiness/students/{db['b']}", headers=h).status_code == 403
    assert client.get(f"/api/skills/students/{db['b']}", headers=h).status_code == 403
    assert client.get("/api/students", headers=h).status_code == 403
    assert client.get("/api/analytics/overview", headers=h).status_code == 403
    assert client.get("/api/students/me", headers=h).json()["id"] == db["a"]


def test_role_restrictions(client, db):
    tpo, admin, stu = auth(client, "tpo"), auth(client, "admin"), auth(client, "sa")
    assert client.get("/api/users", headers=tpo).status_code == 403
    assert client.get("/api/users", headers=admin).status_code == 200
    assert client.get("/api/analytics/system", headers=tpo).status_code == 403
    assert client.get("/api/analytics/system", headers=admin).status_code == 200
    assert client.post("/api/companies", headers=stu, json={"name": "X Corp", "industry": "IT", "role": "Dev"}).status_code == 403


# ---------------- students ----------------
def test_create_and_retrieve_student(client, db):
    h = auth(client, "tpo")
    body = {"student_id": "NEW-001", "name": "Carol New", "department": "IT", "batch": 2027, "semester": 6, "cgpa": 7.9,
            "email": "carol@test.dev", "password": "Secret123!"}
    r = client.post("/api/students", headers=h, json=body)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert client.get(f"/api/students/{sid}", headers=h).json()["student_id"] == "NEW-001"
    assert client.post("/api/students", headers=h, json=body).status_code == 409
    assert client.post("/api/auth/login", json={"email": "carol@test.dev", "password": "Secret123!"}).status_code == 200
    bad = {**body, "student_id": "NEW-002", "email": "c2@test.dev", "cgpa": 11}
    assert client.post("/api/students", headers=h, json=bad).status_code == 422


def test_student_list_filters_and_pagination(client, db):
    h = auth(client, "tpo")
    r = client.get("/api/students", headers=h, params={"search": "alice", "page": 1, "page_size": 5})
    assert r.status_code == 200 and r.json()["total"] == 1
    assert client.get("/api/students", headers=h, params={"page_size": 1}).json()["pages"] == 2
    assert client.get("/api/students/99999", headers=h).status_code == 404


# ---------------- assessments ----------------
def test_assessment_creation_rules(client, db):
    tpo, stu = auth(client, "tpo"), auth(client, "sa")
    body = {"student_id": db["a"], "assessment_type": "QUIZ", "category": "PYTHON", "score": 18, "max_score": 20,
            "assessment_date": date(2026, 6, 1).isoformat()}
    r = client.post("/api/assessments", headers=tpo, json=body)
    assert r.status_code == 201 and r.json()["percentage"] == 90.0
    assert client.post("/api/assessments", headers=tpo, json={**body, "score": 25}).status_code == 422
    assert client.post("/api/assessments", headers=tpo, json={**body, "category": "BOGUS"}).status_code == 422
    assert client.post("/api/assessments", headers=stu, json=body).status_code == 403
    listed = client.get("/api/assessments", headers=stu).json()
    assert len(listed) == 9 and all(a["student_id"] == db["a"] for a in listed)


# ---------------- readiness + ML ----------------
def test_readiness_prediction_and_explanation(client, db):
    h = auth(client, "sa")
    r = client.get(f"/api/readiness/students/{db['a']}", headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    assert 0 <= d["readiness"]["score"] <= 100
    assert abs(sum(x["contribution"] for x in d["readiness"]["dimensions"]) - d["readiness"]["score"]) < 0.2
    assert d["prediction"]["available"] and 0 <= d["prediction"]["probability"] <= 1
    assert d["explanation"]["contributions"] and d["explanation"]["method"]
    weak = client.get(f"/api/readiness/students/{db['b']}", headers=auth(client, "sb")).json()
    assert d["readiness"]["score"] > weak["readiness"]["score"]


def test_snapshot_is_audited(client, db):
    h = auth(client, "sa")
    before = client.get(f"/api/readiness/students/{db['a']}/history", headers=h).json()
    r = client.post(f"/api/readiness/students/{db['a']}/snapshot", headers=h)
    assert r.status_code == 201
    after = client.get(f"/api/readiness/students/{db['a']}/history", headers=h).json()
    assert len(after) == len(before) + 1
    snap = after[-1]
    assert snap["model_version"] and snap["feature_snapshot"]["cgpa"] == 8.3


def test_ml_endpoints(client, db):
    h = auth(client, "tpo")
    info = client.get("/api/ml/info", headers=h).json()
    assert info["selected_model"] in info["models"] and "roc_auc" in info["models"][info["selected_model"]]["test"]
    pred = client.post("/api/ml/predict", headers=h, json={"features": {"cgpa": 8.0, "python_score": 75}})
    assert pred.status_code == 200 and 0 <= pred.json()["prediction"]["probability"] <= 1
    assert client.post("/api/ml/predict", headers=h, json={"features": {"placement_package": 9}}).status_code == 422


# ---------------- companies ----------------
def test_company_eligibility_and_matching(client, db):
    h = auth(client, "tpo")
    cid = client.get("/api/companies", headers=h).json()[0]["id"]
    r = client.get(f"/api/companies/{cid}/matches", headers=h)
    assert r.status_code == 200
    data = r.json()
    names = [m["student_name"] for m in data["matches"]]
    assert names == ["Alice Test"]                       # Bob: CGPA 6.0 < 7.5 and 0/2 required skills
    m = data["matches"][0]
    assert m["eligible"] and m["required_ratio"] == 1.0 and m["reasons"][0].startswith("Eligible because CGPA")
    assert "2/2 required skills" in m["reasons"][0]
    assert 0 < m["overall_match"] <= 100
    all_rows = client.get(f"/api/companies/{cid}/matches", headers=h, params={"only_eligible": False}).json()["matches"]
    bob = next(x for x in all_rows if x["student_name"] == "Bob Test")
    assert not bob["eligible"] and bob["reasons"][0].startswith("Not eligible because CGPA")
    assert data["eligible_count"] == 1


def test_student_company_fit_and_company_crud(client, db):
    stu, tpo = auth(client, "sa"), auth(client, "tpo")
    fit = client.get(f"/api/companies/fit/{db['a']}", headers=stu).json()
    assert fit and fit[0]["match"]["eligible"]
    assert client.get(f"/api/companies/fit/{db['b']}", headers=stu).status_code == 403
    r = client.post("/api/companies", headers=tpo, json={"name": "NewCo", "industry": "IT", "role": "Dev", "minimum_cgpa": 7,
                                                         "required_skills": ["Python"], "preferred_skills": []})
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.patch(f"/api/companies/{cid}", headers=tpo, json={"minimum_cgpa": 6.5}).json()["minimum_cgpa"] == 6.5
    assert client.delete(f"/api/companies/{cid}", headers=tpo).status_code == 200


# ---------------- analytics + projects ----------------
def test_analytics_overview_from_database(client, db):
    h = auth(client, "tpo")
    client.post(f"/api/readiness/students/{db['a']}/snapshot", headers=auth(client, "sa"))
    client.post(f"/api/readiness/students/{db['b']}/snapshot", headers=auth(client, "sb"))
    o = client.get("/api/analytics/overview", headers=h).json()
    assert o["total_students"] == 2 and o["avg_readiness"] is not None
    assert sum(b["count"] for b in o["distribution"]) == 2
    assert client.get("/api/analytics/departments", headers=h).json()[0]["department"] == "CSE"
    assert client.get("/api/analytics/skill-gaps", headers=h).json()


def test_student_project_gets_provisional_quality(client, db):
    stu = auth(client, "sa")
    r = client.post("/api/projects", headers=stu, json={"title": "My App", "quality_score": 99})
    assert r.status_code == 201 and r.json()["quality_score"] == 40.0
