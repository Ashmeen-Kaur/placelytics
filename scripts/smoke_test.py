"""End-to-end smoke test against a RUNNING backend (default http://localhost:8000).

    python -m scripts.smoke_test [--base http://localhost:8000]

Logs in as student, TPO and admin and exercises the main demo flow.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request


def call(base, method, path, token=None, body=None):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    base = ap.parse_args().base.rstrip("/")
    failures = []

    def check(name, cond, extra=""):
        print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if extra and not cond else ""))
        if not cond:
            failures.append(name)

    s, d = call(base, "GET", "/api/health")
    check("health", s == 200 and d["status"] == "ok")
    tok = {}
    for role, email, pw in [("student", "student001@placelytics.demo", "Student@123"), ("tpo", "tpo@placelytics.demo", "Tpo@12345"),
                            ("admin", "admin@placelytics.demo", "Admin@123")]:
        s, d = call(base, "POST", "/api/auth/login", body={"email": email, "password": pw})
        check(f"login {role}", s == 200, str(d))
        tok[role] = d.get("access_token") if s == 200 else None
    if not all(tok.values()):
        sys.exit("Cannot continue without logins. Did you run the seed script?")

    s, me = call(base, "GET", "/api/auth/me", tok["student"])
    sid = me["student_pk"]
    s, det = call(base, "GET", f"/api/readiness/students/{sid}", tok["student"])
    check("student readiness + prediction", s == 200 and det["prediction"]["available"], str(det)[:200])
    check("explanation present", bool(det.get("explanation") and det["explanation"]["contributions"]))
    s, _ = call(base, "GET", f"/api/readiness/students/{sid + 1}", tok["student"])
    check("student blocked from other student", s == 403)
    s, o = call(base, "GET", "/api/analytics/overview", tok["tpo"])
    check("TPO overview", s == 200 and o["total_students"] >= 300, str(o)[:200])
    s, p = call(base, "GET", "/api/students?page_size=5&sort=readiness&order=desc", tok["tpo"])
    check("TPO student list", s == 200 and len(p["items"]) == 5)
    s, cs = call(base, "GET", "/api/companies", tok["tpo"])
    check("companies", s == 200 and len(cs) >= 15)
    s, m = call(base, "GET", f"/api/companies/{cs[0]['id']}/matches", tok["tpo"])
    check("company matches", s == 200 and "matches" in m)
    s, info = call(base, "GET", "/api/ml/info", tok["admin"])
    check("model info (real metrics)", s == 200 and info["models"][info["selected_model"]]["test"]["roc_auc"] > 0.5)
    s, sysc = call(base, "GET", "/api/analytics/system", tok["admin"])
    check("admin system counts", s == 200 and sysc["students"] >= 300)
    # ---- Phase 2 ----
    s, rec = call(base, "GET", f"/api/recommendations/students/{sid}", tok["student"])
    check("recommendations generated from data", s == 200 and len(rec["items"]) > 0, str(rec)[:200])
    s, cf = call(base, "GET", f"/api/companies/fit/{sid}", tok["student"])
    check("company fit with breakdown", s == 200 and "breakdown" in cf[0]["match"])
    s, ans = call(base, "POST", "/api/assistant/ask", tok["student"], {"question": "What should I improve this week?"})
    check("assistant answers with database facts", s == 200 and bool(ans["facts"]), str(ans)[:200])
    s, ans2 = call(base, "POST", "/api/assistant/ask", tok["student"], {"question": "Which students are below 50 readiness?"})
    check("assistant refuses cohort data for students", s == 200 and ans2["facts"] == [])
    s, ia = call(base, "GET", "/api/interventions/analytics", tok["tpo"])
    check("intervention analytics", s == 200 and ia["overall"]["paired"] > 0, str(ia)[:200])
    s, mods = call(base, "GET", "/api/ml/models", tok["admin"])
    check("model registry", s == 200 and any(m["status"] == "active" for m in mods))
    s, mon = call(base, "GET", "/api/ml/monitoring", tok["tpo"])
    check("monitoring report", s == 200 and "feature_drift" in mon)
    s, docs = call(base, "GET", "/api/documents", tok["admin"])
    check("knowledge documents seeded", s == 200 and len(docs) >= 8)
    print("\nALL CHECKS PASSED" if not failures else f"\n{len(failures)} CHECK(S) FAILED: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
