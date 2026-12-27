"""Stores, refreshes and tracks personalised recommendations (rules live in recommendation_logic)."""
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ml.features import compute_features

from app.models import Recommendation
from app.repositories.snapshots import latest_snapshot_map
from app.services import company_service, student_service
from app.services.recommendation_logic import generate, skill_gap_score

OPEN_STATES = ("OPEN", "IN_PROGRESS")


def build_context(db: Session, student) -> Dict:
    snap = latest_snapshot_map(db, [student.id]).get(student.id)
    fits = company_service.fit_for_student(db, student, snap.readiness_score if snap else None)
    feats = compute_features(student_service.student_profile(student))
    counts: Dict[str, int] = {}
    sums: Dict[str, float] = {}
    for a in student.assessments:
        counts[a.category] = counts.get(a.category, 0) + 1
        sums[a.category] = sums.get(a.category, 0.0) + 100.0 * a.score / a.max_score
    return {
        "skills": [{"name": s.skill.name, "proficiency": s.proficiency, "target_level": s.target_level} for s in student.skills],
        "assessment_avg": {c: sums[c] / counts[c] for c in counts}, "assessment_counts": counts,
        "projects": [{"title": p.title, "technology_stack": p.technology_stack, "description": p.description} for p in student.projects],
        "company_fits": [{"company_id": f["company"].id, "company": f["company"].name, "required_skills": f["company"].required_skills or [],
                          "preferred_skills": f["company"].preferred_skills or [], "eligible": f["match"]["eligible"],
                          "required_missing": f["match"]["required_missing"], "overall_match": f["match"]["overall_match"]} for f in fits],
        "resume_score": student.resume_score, "improvement_rate": feats.get("improvement_rate"),
    }


def out(r: Recommendation) -> Dict:
    change = (r.current_value - r.baseline_value) if (r.current_value is not None and r.baseline_value is not None) else None
    return {"id": r.id, "student_id": r.student_id, "dedupe_key": r.dedupe_key, "title": r.title, "category": r.category, "skill": r.skill, "company_id": r.company_id,
            "company": r.company_name, "current_value": r.current_value, "target_value": r.target_value, "baseline_value": r.baseline_value,
            "gap": r.gap, "priority": r.priority, "priority_label": r.priority_label, "rationale": r.rationale, "action": r.action,
            "status": r.status, "progress_change": round(change, 1) if change is not None else None,
            "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None}


def refresh(db: Session, student_pk: int) -> List[Dict]:
    """Regenerate from live data: add new, update existing, auto-resolve those whose gap has closed. Student-chosen statuses persist."""
    student = student_service.load_student(db, student_pk)
    new = {r["dedupe_key"]: r for r in generate(build_context(db, student))}
    existing = {r.dedupe_key: r for r in db.scalars(select(Recommendation).where(Recommendation.student_id == student_pk))}
    now = datetime.now(timezone.utc)
    for key, r in new.items():
        row = existing.get(key)
        fields = dict(title=r["title"], category=r["category"], skill=r["skill"], company_id=r["company_id"], company_name=r["company"],
                      current_value=r["current_value"], target_value=r["target_value"], gap=r["gap"], priority=r["priority"],
                      priority_label=r["priority_label"], rationale=r["rationale"], action=r["action"])
        if row is None:
            db.add(Recommendation(student_id=student_pk, dedupe_key=key, baseline_value=r["current_value"], status="OPEN", **fields))
        else:
            for k, v in fields.items():
                setattr(row, k, v)
            if row.status == "AUTO_RESOLVED":
                row.status, row.completed_at = "OPEN", None
    for key, row in existing.items():
        if key not in new and row.status in OPEN_STATES:
            row.status, row.completed_at = "AUTO_RESOLVED", now
    db.commit()
    return list_for_student(db, student_pk)


def list_for_student(db: Session, student_pk: int) -> List[Dict]:
    rows = db.scalars(select(Recommendation).where(Recommendation.student_id == student_pk)
                      .order_by(Recommendation.priority.desc(), Recommendation.id)).all()
    return [out(r) for r in rows]


def set_status(db: Session, rec_id: int, status: str, student_pk_allowed: Optional[int]) -> Dict:
    row = db.get(Recommendation, rec_id)
    if not row or (student_pk_allowed is not None and row.student_id != student_pk_allowed):
        raise HTTPException(404, "Recommendation not found")
    row.status = status
    row.completed_at = datetime.now(timezone.utc) if status == "COMPLETED" else None
    db.commit()
    db.refresh(row)
    return out(row)


def summary(db: Session, student_pk: int) -> Dict:
    student = student_service.load_student(db, student_pk)
    recs = list_for_student(db, student_pk)
    by_status: Dict[str, int] = {}
    for r in recs:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    improved = [r for r in recs if r["category"] == "SKILL" and (r["progress_change"] or 0) > 0]
    return {"skill_gap_score": skill_gap_score([{"proficiency": s.proficiency, "target_level": s.target_level} for s in student.skills]),
            "by_status": by_status, "skills_improved_since_generated": len(improved),
            "note": "Skill-gap score = mean positive gap (0-100, lower is better). It is separate from the readiness score, ML probability, company-match score and recommendation priority."}
