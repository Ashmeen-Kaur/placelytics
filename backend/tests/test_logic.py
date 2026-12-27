"""Tests for the pure-logic modules (no database / web framework needed)."""
import io

import pytest

from app.services import csv_logic, intervention_logic, rag_logic, recommendation_logic as reco, resume_logic as rl


# ---------------- recommendations ----------------
def ctx(**kw):
    base = {"skills": [{"name": "Python", "proficiency": 40, "target_level": 80}, {"name": "SQL", "proficiency": 75, "target_level": 80},
                       {"name": "Docker", "proficiency": 20, "target_level": 70}],
            "assessment_avg": {"PYTHON": 45.0, "SQL": 80.0}, "assessment_counts": {"PYTHON": 2, "SQL": 2},
            "projects": [{"title": "Blog", "technology_stack": "Django, SQL", "description": ""}],
            "company_fits": [{"company_id": 1, "company": "Acme", "required_skills": ["Python", "Docker", "Git"], "preferred_skills": ["SQL"],
                              "eligible": False, "required_missing": ["Docker", "Git"], "overall_match": 55.0}],
            "resume_score": 0.0, "improvement_rate": -6.0}
    base.update(kw)
    return base


def test_recommendations_are_data_driven_and_prioritised():
    recs = reco.generate(ctx(), {"max_recommendations": 50})
    assert recs and all(r["rationale"] and r["action"] and r["priority_label"] in ("High", "Medium", "Low") for r in recs)
    skill = {r["skill"]: r for r in recs if r["category"] == "SKILL"}
    assert skill["Python"]["gap"] == 40 and "SQL" in skill and skill["SQL"]["gap"] == 5
    assert skill["Python"]["priority"] > skill["SQL"]["priority"]
    assert any(r["category"] == "COMPANY" and r["company"] == "Acme" for r in recs)
    assert any(r["category"] == "ACTION" and "resume" in r["title"].lower() for r in recs)
    assert [r["priority"] for r in recs] == sorted((r["priority"] for r in recs), reverse=True)


def test_recommendations_differ_between_students_and_empty_when_no_gaps():
    a = reco.generate(ctx())
    b = reco.generate(ctx(skills=[{"name": "Java", "proficiency": 90, "target_level": 80}], company_fits=[], resume_score=70.0,
                          improvement_rate=1.0, assessment_counts={c: 1 for c in reco.CATEGORY_LABEL},
                          assessment_avg={c: 80.0 for c in reco.CATEGORY_LABEL}))
    assert {r["dedupe_key"] for r in a} != {r["dedupe_key"] for r in b}
    assert b == []


def test_priority_weights_are_configurable():
    recs = reco.generate(ctx(), {"weights": {"gap": 1.0, "company": 0.0, "evidence": 0.0}, "max_recommendations": 50})
    assert next(r for r in recs if r["dedupe_key"] == "SKILL:Python")["priority"] == 80.0   # 100 * 40/50


def test_skill_gap_score():
    assert reco.skill_gap_score([{"proficiency": 50, "target_level": 80}, {"proficiency": 90, "target_level": 80}]) == 15.0
    assert reco.skill_gap_score([]) is None


# ---------------- resume ----------------
SAMPLE = """Asha Verma
github.com/asha-v
EDUCATION
B.Tech Computer Science, Example Institute, CGPA 8.2
SKILLS
Python, Java, SQL, Git, Docker, Machine Learning
PROJECTS
- Placement predictor using Python and scikit-learn with SQL storage
- Inventory app in Java with MySQL backend
CERTIFICATIONS
- AWS Cloud Practitioner (Amazon Web Services)
EXPERIENCE
- Software intern: built REST endpoints in Python and wrote SQL queries for reports
"""


def test_skill_detection_has_no_false_positives():
    found = rl.detect_skills("I know JavaScript and MySQL. Also html and css.")
    assert "JavaScript" in found and "SQL" in found and "Java" not in found
    assert rl.detect_skills("") == []


def test_parse_and_score_with_target():
    parsed = rl.parse_resume(SAMPLE)
    assert {"education", "skills", "projects", "certifications", "experience"} <= set(parsed["sections_found"])
    assert "Python" in parsed["detected_skills"] and "Docker" in parsed["detected_skills"]
    res = rl.score_resume(parsed, {"required": ["Python", "SQL", "Kubernetes"], "preferred": ["Docker"]})
    assert res["required_missing"] == ["Kubernetes"] and set(res["required_found"]) == {"Python", "SQL"}
    assert 0 <= res["overall"] <= 100 and res["type"] == "rule_based"
    assert any("Kubernetes" in s for s in res["suggestions"])
    no_target = rl.score_resume(parsed)
    assert no_target["scores"]["keyword_coverage"] is None and "keyword_coverage" not in no_target["weights_used"]


def test_empty_resume_scores_low_without_inventing_content():
    parsed = rl.parse_resume("")
    assert parsed["detected_skills"] == [] and parsed["projects"] == []
    assert rl.score_resume(parsed)["overall"] < 25


def _pdf_bytes(text: str) -> bytes:
    pytest.importorskip("reportlab")
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in text.splitlines():
        c.drawString(40, y, line)
        y -= 14
    c.save()
    return buf.getvalue()


def test_pdf_extraction_roundtrip_and_failures():
    pytest.importorskip("pypdf")
    pages = rl.extract_pdf_pages(_pdf_bytes(SAMPLE))
    assert "Python" in pages[0] and "EDUCATION" in pages[0]
    with pytest.raises(rl.ExtractionError):
        rl.extract_pdf_pages(b"this is not a pdf at all")
    assert "".join(rl.extract_pdf_pages(_pdf_bytes(""))).strip() == ""


# ---------------- RAG ----------------
DOCS = [("Eligibility policy", "Students need a minimum CGPA of 7.0 and no active backlogs to sit for placement drives."),
        ("Interview preparation", "For technical interviews practise data structures, SQL joins and explain project architecture clearly."),
        ("Dress code", "Formal attire is required on campus recruitment day. Carry printed resume copies.")]


def build_index():
    items = []
    for title, text in DOCS:
        for ch in rag_logic.chunk_pages([(1, text)]):
            items.append({**ch, "title": title, "source_type": "policy" if "policy" in title else "guide"})
    return rag_logic.VectorIndex().fit(items)


def test_chunking_overlap_and_metadata():
    long = "\n\n".join(f"Paragraph {i} " + "word " * 60 for i in range(12))
    chunks = rag_logic.chunk_pages([(3, long)], size=500, overlap=80)
    assert len(chunks) > 3 and all(c["page"] == 3 and len(c["text"]) <= 900 for c in chunks)


def test_retrieval_returns_relevant_source_with_scores():
    idx = build_index()
    hit = idx.search("what CGPA do I need to be eligible for placement", k=2)
    assert hit and hit[0]["title"] == "Eligibility policy" and hit[0]["score"] > 0
    assert idx.search("SQL joins interview", k=1)[0]["title"] == "Interview preparation"
    assert idx.search("zzzz qqqq xxxx", k=3) == []
    assert all(h["source_type"] == "guide" for h in idx.search("interview attire", allow=lambda it: it["source_type"] == "guide"))


# ---------------- interventions ----------------
def test_intervention_summary_numbers():
    rows = [{"pre": 50, "post": 60, "completed": True}, {"pre": 40, "post": 41, "completed": True}, {"pre": 70, "post": 60, "completed": False},
            {"pre": 55, "post": None, "completed": False}, {"pre": None, "post": 80, "completed": False}]
    s = intervention_logic.summarize(rows)
    assert (s["participants"], s["paired"], s["missing_post"], s["missing_pre"]) == (5, 3, 1, 1)
    assert s["mean_change_pp"] == pytest.approx((10 + 1 - 10) / 3, abs=0.01)
    assert (s["improved"], s["stable"], s["declined"]) == (1, 1, 1)
    assert "cause" in s["note"].lower()
    assert intervention_logic.summarize([])["mean_change_pp"] is None


def test_comparison_and_grouping():
    p = [{"pre": 50, "post": 60, "department": "CSE"}, {"pre": 40, "post": 52, "department": "IT"}]
    c = [{"pre": 50, "post": 52}, {"pre": 60, "post": 61}]
    out = intervention_logic.with_comparison(p, c)
    assert out["difference_in_mean_change_pp"] == pytest.approx(11 - 1.5)
    assert {g["department"] for g in intervention_logic.group_by(p, "department")} == {"CSE", "IT"}


# ---------------- CSV import / export ----------------
GOOD = b"student_id,name,department,batch,semester,cgpa\nS001,Ann Lee,CSE,2027,6,8.4\nS002,Bo Ray,IT,2027,6,7.1\n"


def test_csv_valid_rows():
    res = csv_logic.validate("students", csv_logic.parse_csv(GOOD), {"students_existing": set()})
    assert len(res["valid_rows"]) == 2 and res["errors"] == []


def test_csv_reports_row_level_errors():
    bad = b"student_id,name,department,batch,semester,cgpa\nS001,Ann,CSE,2027,6,11\nS001,Bo Ray,IT,2027,6,7\nS003,Cy Dee,IT,abc,6,7\nS004,Di Fo,IT,2027,6,7\n"
    res = csv_logic.validate("students", csv_logic.parse_csv(bad), {"students_existing": {"S004"}})
    fields = {(e["row"], e["field"]) for e in res["errors"]}
    assert (2, "cgpa") in fields and (3, "student_id") in fields and (4, "batch") in fields and (5, "student_id") in fields
    assert res["valid_rows"] == []


def test_csv_missing_columns_and_references_and_limits():
    res = csv_logic.validate("students", csv_logic.parse_csv(b"student_id,name\nS1,Ann\n"))
    assert res["missing_columns"] and not res["valid_rows"]
    a = b"student_id,assessment_type,category,score,max_score,assessment_date\nS9,QUIZ,SQL,8,10,2026-01-02\nS1,QUIZ,SQL,12,10,2026-01-02\nS1,QUIZ,SQL,8,10,2026-01-02\n"
    out = csv_logic.validate("assessments", csv_logic.parse_csv(a), {"students": {"S1"}})
    assert [e["row"] for e in out["errors"]] == [2, 3] and len(out["valid_rows"]) == 1
    with pytest.raises(csv_logic.CsvError):
        csv_logic.parse_csv(b"\xff\xfe\x00bad")
    with pytest.raises(csv_logic.CsvError):
        csv_logic.validate("nonsense", [])


def test_csv_export_neutralises_formula_injection():
    out = csv_logic.to_csv(["name"], [["=cmd|' /C calc'!A0"], ["Normal"]])
    assert "'=cmd" in out and "Normal" in out


# ---------------- demo import files stay valid ----------------
def test_demo_import_files_validate_in_live_run_order():
    import pandas as pd
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    syn, demo = root / "data" / "synthetic", root / "data" / "import_demo"
    if not (syn / "students.csv").exists():
        pytest.skip("synthetic data not generated")
    st, sk = set(pd.read_csv(syn / "students.csv").student_id), set(pd.read_csv(syn / "skills.csv").name)
    co, pl = set(pd.read_csv(syn / "companies.csv").name), set(pd.read_csv(syn / "placements.csv").student_id)

    def check(kind, name):
        ex = {"students": st, "companies": co, "skills": sk, "students_existing": st, "skills_existing": sk,
              "companies_existing": co, "outcomes_existing": pl}
        return csv_logic.validate(kind, csv_logic.parse_csv((demo / name).read_bytes()), ex)

    r = check("students", "1_students_demo.csv"); assert not r["errors"] and len(r["valid_rows"]) == 8; st |= {x["student_id"] for x in r["valid_rows"]}
    r = check("skills", "2_skills_demo.csv"); assert not r["errors"]; sk |= {x["name"] for x in r["valid_rows"]}
    r = check("companies", "3_companies_demo.csv"); assert not r["errors"]; co |= {x["name"] for x in r["valid_rows"]}
    assert not check("assessments", "4_assessments_demo.csv")["errors"]
    assert not check("outcomes", "5_outcomes_demo.csv")["errors"]
    bad = check("students", "bad_students_with_errors.csv")
    assert {e["row"] for e in bad["errors"]} == {3, 4, 5, 6, 7}
    assert len(check("assessments", "bad_assessments_with_errors.csv")["errors"]) == 4
    assert check("companies", "bad_companies_missing_column.csv")["missing_columns"] == ["minimum_cgpa"]
