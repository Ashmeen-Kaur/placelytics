"""Aggregations for the TPO / Admin dashboards (everything computed from the database)."""
from collections import defaultdict
from typing import Dict, List, Optional

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from ml.readiness import band as readiness_band

from app.core.config import settings
from app.models import (Assessment, Certification, Company, Placement, Project, ReadinessSnapshot, Skill, Student,
                        StudentSkill, User)
from app.repositories.snapshots import latest_join


def _rows(db: Session, department: Optional[str], batch: Optional[int]):
    mx, snap = latest_join()
    stmt = (select(Student.id, Student.department, Student.batch, Student.cgpa, snap.readiness_score,
                   snap.prediction_probability, Placement.id.label("placement_id"), Placement.package)
            .select_from(Student).outerjoin(mx, mx.c.sid == Student.id)
            .outerjoin(snap, and_(snap.student_id == Student.id, snap.created_at == mx.c.mx))
            .outerjoin(Placement, Placement.student_id == Student.id))
    if department:
        stmt = stmt.where(Student.department == department)
    if batch:
        stmt = stmt.where(Student.batch == batch)
    return db.execute(stmt).all()


def _avg(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 2) if vals else None


def overview(db: Session, department: Optional[str] = None, batch: Optional[int] = None) -> Dict:
    rows = _rows(db, department, batch)
    scores = [r.readiness_score for r in rows if r.readiness_score is not None]
    hist = [r for r in rows if r.batch <= settings.HISTORICAL_BATCH_MAX]
    placed = [r for r in hist if r.placement_id is not None]
    bands = defaultdict(int)
    for s in scores:
        bands[readiness_band(s)] += 1
    bins = [{"range": f"{i}-{i + 10}", "from": i, "count": 0} for i in range(0, 100, 10)]
    for s in scores:
        bins[min(int(s // 10), 9)]["count"] += 1
    by_batch = defaultdict(lambda: [0, 0])
    for r in hist:
        by_batch[r.batch][0] += 1
        by_batch[r.batch][1] += 1 if r.placement_id is not None else 0
    return {
        "total_students": len(rows),
        "current_students": sum(1 for r in rows if r.batch > settings.HISTORICAL_BATCH_MAX),
        "historical_students": len(hist),
        "avg_readiness": _avg(scores),
        "avg_cgpa": _avg([r.cgpa for r in rows]),
        "placement_rate": round(100.0 * len(placed) / len(hist), 1) if hist else None,
        "placed_count": len(placed),
        "avg_package_lpa": _avg([r.package for r in placed]),
        "ready_threshold": settings.READY_THRESHOLD, "at_risk_threshold": settings.AT_RISK_THRESHOLD,
        "above_ready_threshold": sum(1 for s in scores if s >= settings.READY_THRESHOLD),
        "below_at_risk_threshold": sum(1 for s in scores if s < settings.AT_RISK_THRESHOLD),
        "bands": [{"band": b, "count": bands.get(b, 0)} for b in ("Placement Ready", "Developing", "Needs Support")],
        "distribution": bins,
        "placement_by_batch": [{"batch": b, "students": v[0], "placed": v[1],
                                "rate": round(100.0 * v[1] / v[0], 1)} for b, v in sorted(by_batch.items())],
    }


def departments(db: Session, batch: Optional[int] = None) -> List[Dict]:
    rows = _rows(db, None, batch)
    groups = defaultdict(list)
    for r in rows:
        groups[r.department].append(r)
    out = []
    for dept, rs in groups.items():
        hist = [r for r in rs if r.batch <= settings.HISTORICAL_BATCH_MAX]
        placed = [r for r in hist if r.placement_id is not None]
        out.append({"department": dept, "students": len(rs), "avg_cgpa": _avg([r.cgpa for r in rs]),
                    "avg_readiness": _avg([r.readiness_score for r in rs]),
                    "placement_rate": round(100.0 * len(placed) / len(hist), 1) if hist else None,
                    "historical_students": len(hist)})
    out.sort(key=lambda d: d["avg_readiness"] or 0, reverse=True)
    return out


def skill_gaps(db: Session, department: Optional[str] = None, batch: Optional[int] = None, limit: int = 15) -> List[Dict]:
    gap = case((StudentSkill.target_level > StudentSkill.proficiency, StudentSkill.target_level - StudentSkill.proficiency),
               else_=0.0)
    stmt = (select(Skill.name, Skill.category, func.count(StudentSkill.student_id).label("n"),
                   func.avg(StudentSkill.proficiency).label("avg_prof"), func.avg(StudentSkill.target_level).label("avg_target"),
                   func.avg(gap).label("avg_gap"), func.sum(case((gap > 0, 1), else_=0)).label("below"))
            .join(StudentSkill, StudentSkill.skill_id == Skill.id).join(Student, Student.id == StudentSkill.student_id)
            .group_by(Skill.name, Skill.category).order_by(func.avg(gap).desc()).limit(limit))
    if department:
        stmt = stmt.where(Student.department == department)
    if batch:
        stmt = stmt.where(Student.batch == batch)
    return [{"skill": r.name, "category": r.category, "students": int(r.n), "avg_proficiency": round(float(r.avg_prof), 1),
             "avg_target": round(float(r.avg_target), 1), "avg_gap": round(float(r.avg_gap), 1),
             "below_target": int(r.below or 0)} for r in db.execute(stmt)]


def filters(db: Session) -> Dict:
    return {"departments": sorted(db.scalars(select(Student.department).distinct())),
            "batches": sorted(db.scalars(select(Student.batch).distinct()))}


def system_counts(db: Session) -> Dict:
    count = lambda m: db.scalar(select(func.count()).select_from(m)) or 0
    roles = {r: n for r, n in db.execute(select(User.role, func.count()).group_by(User.role))}
    return {"users": count(User), "users_by_role": roles, "students": count(Student), "companies": count(Company),
            "assessments": count(Assessment), "projects": count(Project), "certifications": count(Certification),
            "placements": count(Placement), "readiness_snapshots": count(ReadinessSnapshot), "skills": count(Skill)}


def department_improvement(db: Session) -> List[Dict]:
    """Mean change in readiness between each student's first and latest stored snapshot (current batches, >= 2 snapshots)."""
    snaps = db.execute(select(ReadinessSnapshot.student_id, ReadinessSnapshot.readiness_score, ReadinessSnapshot.created_at)
                       .order_by(ReadinessSnapshot.created_at)).all()
    per: Dict[int, List[float]] = defaultdict(list)
    for sid, score, _ in snaps:
        per[sid].append(score)
    studs = {s.id: s for s in db.scalars(select(Student).where(Student.batch > settings.HISTORICAL_BATCH_MAX))}
    groups: Dict[str, List[float]] = defaultdict(list)
    for sid, scores in per.items():
        if sid in studs and len(scores) >= 2:
            groups[studs[sid].department].append(scores[-1] - scores[0])
    out = [{"department": d, "students": len(v), "mean_readiness_change": round(sum(v) / len(v), 2)} for d, v in groups.items()]
    out.sort(key=lambda r: -r["mean_readiness_change"])
    return out
