"""Query helpers for readiness snapshots (audit trail)."""
from typing import Dict, Iterable, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from app.models import ReadinessSnapshot, Student


def latest_join():
    """Return (base select of (Student, latest snapshot), snapshot alias, subquery) for joins."""
    mx = (select(ReadinessSnapshot.student_id.label("sid"), func.max(ReadinessSnapshot.created_at).label("mx"))
          .group_by(ReadinessSnapshot.student_id).subquery())
    snap = aliased(ReadinessSnapshot)
    return mx, snap


def latest_snapshot_map(db: Session, student_ids: Optional[Iterable[int]] = None) -> Dict[int, ReadinessSnapshot]:
    stmt = select(ReadinessSnapshot).order_by(ReadinessSnapshot.created_at.asc(), ReadinessSnapshot.id.asc())
    if student_ids is not None:
        stmt = stmt.where(ReadinessSnapshot.student_id.in_(list(student_ids)))
    out: Dict[int, ReadinessSnapshot] = {}
    for s in db.scalars(stmt):
        out[s.student_id] = s
    return out


def history(db: Session, student_id: int, limit: int = 60) -> List[ReadinessSnapshot]:
    stmt = (select(ReadinessSnapshot).where(ReadinessSnapshot.student_id == student_id)
            .order_by(ReadinessSnapshot.created_at.desc(), ReadinessSnapshot.id.desc()).limit(limit))
    return list(reversed(list(db.scalars(stmt))))
