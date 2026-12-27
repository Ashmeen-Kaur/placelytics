"""Training-intervention analytics from real assessment records."""
from datetime import date, timedelta
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Assessment, Intervention, InterventionParticipant, Student
from app.services import intervention_logic as il

WINDOW_DAYS = 90   # how far before start / after end an auto-linked assessment may be


def _pct(a: Optional[Assessment]) -> Optional[float]:
    return round(100.0 * a.score / a.max_score, 2) if a else None


def auto_link(db: Session, iv: Intervention) -> int:
    """For participants without linked pre/post assessments, link by date rule (latest <= start, earliest >= end)."""
    changed = 0
    for p in iv.participants:
        q = select(Assessment).where(Assessment.student_id == p.student_id, Assessment.category == iv.skill_category)
        if p.pre_assessment_id is None:
            pre = db.scalars(q.where(Assessment.assessment_date <= iv.start_date,
                                     Assessment.assessment_date >= iv.start_date - timedelta(days=WINDOW_DAYS))
                             .order_by(Assessment.assessment_date.desc()).limit(1)).first()
            if pre:
                p.pre_assessment_id, changed = pre.id, changed + 1
        if p.post_assessment_id is None:
            post = db.scalars(q.where(Assessment.assessment_date >= iv.end_date,
                                      Assessment.assessment_date <= iv.end_date + timedelta(days=WINDOW_DAYS))
                              .order_by(Assessment.assessment_date.asc()).limit(1)).first()
            if post:
                p.post_assessment_id, changed = post.id, changed + 1
    db.commit()
    return changed


def load(db: Session, iv_id: int) -> Intervention:
    iv = db.scalars(select(Intervention).where(Intervention.id == iv_id).options(
        selectinload(Intervention.participants).selectinload(InterventionParticipant.student),
        selectinload(Intervention.participants).selectinload(InterventionParticipant.pre_assessment),
        selectinload(Intervention.participants).selectinload(InterventionParticipant.post_assessment))).first()
    if not iv:
        raise HTTPException(404, "Intervention not found")
    return iv


def participant_rows(iv: Intervention) -> List[Dict]:
    return [{"student_id": p.student_id, "student_code": p.student.student_id, "student_name": p.student.name,
             "department": p.student.department, "batch": p.student.batch, "pre": _pct(p.pre_assessment), "post": _pct(p.post_assessment),
             "completed": p.completed, "attendance": p.attendance_pct} for p in iv.participants]


def comparison_rows(db: Session, iv: Intervention) -> List[Dict]:
    """Non-participants (same departments) measured over the same window - descriptive context only."""
    part_ids = {p.student_id for p in iv.participants}
    depts = {p.student.department for p in iv.participants}
    q = select(Assessment, Student).join(Student, Student.id == Assessment.student_id).where(
        Assessment.category == iv.skill_category,
        Assessment.assessment_date >= iv.start_date - timedelta(days=WINDOW_DAYS),
        Assessment.assessment_date <= iv.end_date + timedelta(days=WINDOW_DAYS))
    by: Dict[int, List] = {}
    for a, s in db.execute(q):
        if s.id in part_ids or (depts and s.department not in depts):
            continue
        by.setdefault(s.id, []).append((a, s))
    rows = []
    for sid, items in by.items():
        pre = [a for a, _ in items if a.assessment_date <= iv.start_date]
        post = [a for a, _ in items if a.assessment_date >= iv.end_date]
        if pre and post:
            rows.append({"student_id": sid, "department": items[0][1].department,
                         "pre": _pct(max(pre, key=lambda a: a.assessment_date)), "post": _pct(min(post, key=lambda a: a.assessment_date)),
                         "completed": False})
    return rows


def detail(db: Session, iv_id: int) -> Dict:
    iv = load(db, iv_id)
    rows = participant_rows(iv)
    comp = comparison_rows(db, iv)
    return {"id": iv.id, "name": iv.name, "description": iv.description, "skill_category": iv.skill_category, "department": iv.department,
            "start_date": iv.start_date.isoformat(), "end_date": iv.end_date.isoformat(), "summary": il.summarize(rows),
            "by_department": il.group_by(rows, "department"), "participants": rows,
            "comparison": il.with_comparison(rows, comp) if comp else None}


def list_all(db: Session) -> List[Dict]:
    out = []
    for iv0 in db.scalars(select(Intervention).order_by(Intervention.start_date.desc())):
        iv = load(db, iv0.id)
        s = il.summarize(participant_rows(iv))
        out.append({"id": iv.id, "name": iv.name, "skill_category": iv.skill_category, "department": iv.department,
                    "start_date": iv.start_date.isoformat(), "end_date": iv.end_date.isoformat(), "participants": s["participants"],
                    "paired": s["paired"], "mean_change_pp": s["mean_change_pp"]})
    return out


def analytics(db: Session, department: Optional[str] = None, skill: Optional[str] = None, batch: Optional[int] = None,
              start: Optional[date] = None, end: Optional[date] = None) -> Dict:
    rows: List[Dict] = []
    for iv0 in db.scalars(select(Intervention)):
        if (skill and iv0.skill_category != skill) or (start and iv0.end_date < start) or (end and iv0.start_date > end):
            continue
        iv = load(db, iv0.id)
        for r in participant_rows(iv):
            if (department and r["department"] != department) or (batch and r["batch"] != batch):
                continue
            rows.append({**r, "intervention": iv.name, "skill": iv.skill_category})
    return {"filters": {"department": department, "skill": skill, "batch": batch, "start": start, "end": end},
            "overall": il.summarize(rows), "by_skill": il.group_by(rows, "skill"), "by_department": il.group_by(rows, "department"),
            "by_intervention": il.group_by(rows, "intervention"), "rows": len(rows), "note": il.CAUSAL_NOTE,
            "data_label": "Demo interventions are SYNTHETIC; no real training programme is represented."}


def create(db: Session, user_id: int, body: Dict) -> Intervention:
    iv = Intervention(name=body["name"], description=body.get("description", ""), skill_category=body["skill_category"],
                      department=body.get("department"), start_date=body["start_date"], end_date=body["end_date"], created_by=user_id)
    db.add(iv)
    db.commit()
    db.refresh(iv)
    return iv


def add_participants(db: Session, iv_id: int, entries: List[Dict]) -> int:
    iv = load(db, iv_id)
    have = {p.student_id for p in iv.participants}
    added = 0
    for e in entries:
        if e["student_id"] in have or not db.get(Student, e["student_id"]):
            continue
        db.add(InterventionParticipant(intervention_id=iv_id, student_id=e["student_id"], completed=e.get("completed", False),
                                       attendance_pct=e.get("attendance_pct")))
        added += 1
    db.commit()
    if added:
        auto_link(db, load(db, iv_id))
    return added
