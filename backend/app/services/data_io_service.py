"""Validated CSV import (preview -> confirm, all-or-nothing transaction) and CSV exports (no passwords/tokens/resume contents)."""
import secrets
import time
from typing import Dict

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ml.readiness import band

from app.models import Assessment, Company, Placement, Skill, Student
from app.repositories.snapshots import latest_join
from app.services import analytics_service, company_service, csv_logic, intervention_service, readiness_service, student_service

_PENDING: Dict[str, Dict] = {}
TTL = 15 * 60


def _existing(db: Session) -> Dict[str, set]:
    students, companies, skills = (set(db.scalars(select(Student.student_id))), set(db.scalars(select(Company.name))),
                                   set(db.scalars(select(Skill.name))))
    placed = {s.student_id for s in db.scalars(select(Student).join(Placement, Placement.student_id == Student.id))}
    return {"students": students, "companies": companies, "skills": skills, "students_existing": students,
            "skills_existing": skills, "companies_existing": companies, "outcomes_existing": placed}


def preview(db: Session, kind: str, content: bytes, user_id: int) -> Dict:
    try:
        res = csv_logic.validate(kind, csv_logic.parse_csv(content), _existing(db))
    except csv_logic.CsvError as exc:
        raise HTTPException(422, str(exc))
    now = time.time()
    for k in [k for k, v in _PENDING.items() if v["exp"] < now]:
        _PENDING.pop(k, None)
    token = secrets.token_urlsafe(16)
    can_commit = not res["errors"] and bool(res["valid_rows"])
    if can_commit:
        _PENDING[token] = {"kind": kind, "rows": res["valid_rows"], "user": user_id, "exp": now + TTL}
    return {"token": token if can_commit else None, "kind": kind, "total_rows": res["total_rows"], "valid_count": len(res["valid_rows"]),
            "error_count": len(res["errors"]), "errors": res["errors"][:200], "missing_columns": res["missing_columns"],
            "unknown_columns": res["unknown_columns"], "sample": [{k: str(v) for k, v in r.items()} for r in res["valid_rows"][:5]],
            "can_commit": can_commit,
            "transaction_rule": "All-or-nothing: the import is committed only when every row is valid; otherwise nothing is written."}


def commit(db: Session, token: str, user_id: int) -> Dict:
    job = _PENDING.get(token)
    if not job or job["exp"] < time.time() or job["user"] != user_id:
        raise HTTPException(404, "Import preview expired or not found. Upload the file again.")
    kind, rows = job["kind"], job["rows"]
    touched: set = set()
    try:
        if kind == "students":
            for r in rows:
                db.add(Student(student_id=r["student_id"], name=r["name"], department=r["department"], batch=r["batch"],
                               semester=r["semester"], cgpa=r["cgpa"], resume_score=r.get("resume_score", 0.0)))
        elif kind == "skills":
            for r in rows:
                db.add(Skill(name=r["name"], category=r["category"]))
        elif kind == "companies":
            for r in rows:
                db.add(Company(name=r["name"], industry=r["industry"], role=r["role"], minimum_cgpa=r["minimum_cgpa"],
                               minimum_readiness=r.get("minimum_readiness", 0.0), required_skills=r.get("required_skills", []),
                               preferred_skills=r.get("preferred_skills", []), description=r.get("description", "")))
        elif kind == "assessments":
            ids = {s.student_id: s.id for s in db.scalars(select(Student))}
            for r in rows:
                db.add(Assessment(student_id=ids[r["student_id"]], assessment_type=r["assessment_type"], category=r["category"],
                                  score=r["score"], max_score=r["max_score"], assessment_date=r["assessment_date"]))
                touched.add(ids[r["student_id"]])
        elif kind == "outcomes":
            ids = {s.student_id: s.id for s in db.scalars(select(Student))}
            comps = {c.name: c.id for c in db.scalars(select(Company))}
            for r in rows:
                db.add(Placement(student_id=ids[r["student_id"]], company_id=comps[r["company"]], role=r["role"], package=r["package"],
                                 placement_date=r["placement_date"]))
        db.commit()                       # single transaction
    except Exception as exc:
        db.rollback()
        raise HTTPException(400, f"Import failed and was rolled back: {exc.__class__.__name__}")
    _PENDING.pop(token, None)
    refreshed = 0
    if kind == "students":
        for s in db.scalars(select(Student).where(Student.profile_completeness == 0.0)).all():
            student_service.refresh_completeness(db, s)
        db.commit()
    if kind == "assessments" and len(touched) <= 150:
        for sid in touched:                # keep readiness snapshots current for the affected students
            readiness_service.refresh_after_change(db, sid)
            refreshed += 1
    return {"kind": kind, "imported": len(rows), "snapshots_refreshed": refreshed,
            "note": "Imported outcomes are stored for reporting only; they are not used to retrain the model automatically."}


def export_students(db: Session) -> str:
    mx, snap = latest_join()
    placed = set(db.scalars(select(Placement.student_id)))
    rows = db.execute(select(Student, snap).select_from(Student).outerjoin(mx, mx.c.sid == Student.id)
                      .outerjoin(snap, and_(snap.student_id == Student.id, snap.created_at == mx.c.mx)).order_by(Student.student_id)).all()
    return csv_logic.to_csv(
        ["student_id", "name", "department", "batch", "cgpa", "readiness_score", "readiness_band", "ml_probability", "ml_label", "model_version", "placed"],
        [[s.student_id, s.name, s.department, s.batch, s.cgpa, sn.readiness_score if sn else "", band(sn.readiness_score) if sn else "",
          round(sn.prediction_probability, 4) if sn else "", sn.prediction_label if sn else "", sn.model_version if sn else "",
          "yes" if s.id in placed else "no"] for s, sn in rows])


def export_skill_gaps(db: Session, department=None, batch=None) -> str:
    rows = analytics_service.skill_gaps(db, department, batch, limit=100)
    return csv_logic.to_csv(["skill", "category", "students", "avg_proficiency", "avg_target", "avg_gap", "below_target"],
                            [[r["skill"], r["category"], r["students"], r["avg_proficiency"], r["avg_target"], r["avg_gap"], r["below_target"]] for r in rows])


def export_company_matches(db: Session, company: Company) -> str:
    res = company_service.match_students(db, company, only_eligible=False, limit=500)
    return csv_logic.to_csv(
        ["rank", "student_id", "name", "department", "batch", "cgpa", "eligible", "overall_match", "skill_match", "assessment_readiness",
         "project_relevance", "readiness", "missing_required_skills"],
        [[m["rank"], m["student_code"], m["student_name"], m["department"], m["batch"], m["cgpa"], "yes" if m["eligible"] else "no",
          m["overall_match"], m["skill_match"], m["assessment_readiness"], m["project_relevance"],
          m["readiness_score"] if m["readiness_score"] is not None else "", "; ".join(m["required_missing"])] for m in res["matches"]])


def export_interventions(db: Session, **filters) -> str:
    d = intervention_service.analytics(db, **filters)
    cols = ("participants", "paired", "mean_pre", "mean_post", "mean_change_pp", "improved", "stable", "declined")
    rows = [["overall", "all matching interventions"] + [d["overall"][c] for c in cols]]
    for scope, key, groups in (("intervention", "intervention", d["by_intervention"]), ("skill", "skill", d["by_skill"]),
                               ("department", "department", d["by_department"])):
        rows += [[scope, g[key]] + [g[c] for c in cols] for g in groups]
    return csv_logic.to_csv(["scope", "name", *cols], rows)
