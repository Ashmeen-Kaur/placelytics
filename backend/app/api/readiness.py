from typing import List

from fastapi import APIRouter, Depends

from ml.readiness import DESCRIPTIONS, WEIGHTS, BAND_DEVELOPING, BAND_READY
from sqlalchemy.orm import Session

from app.api.deps import STAFF, ensure_student_access, require_roles
from app.core.database import get_db
from app.models import Role, User
from app.repositories import snapshots as snap_repo
from app.schemas.readiness import ReadinessDetail, SnapshotOut
from app.services import readiness_service, student_service

router = APIRouter(prefix="/api/readiness", tags=["readiness"])
ALLOWED = (*STAFF, Role.STUDENT)


@router.get("/methodology")
def methodology(_: User = Depends(require_roles(*ALLOWED))):
    return {"weights": WEIGHTS, "descriptions": DESCRIPTIONS,
            "bands": {"Placement Ready": f">= {BAND_READY}", "Developing": f"{BAND_DEVELOPING} - {BAND_READY}",
                      "Needs Support": f"< {BAND_DEVELOPING}"},
            "note": "The readiness score is a transparent, rule-based evidence index. It is separate from the ML "
                    "placement probability, which is learned from historical outcomes."}


@router.get("/students/{student_pk}", response_model=ReadinessDetail)
def readiness_for_student(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    """Live computation (nothing stored). History comes from stored snapshots."""
    ensure_student_access(db, user, student_pk)
    return readiness_service.build_detail(db, student_service.load_student(db, student_pk), persist=False)


@router.post("/students/{student_pk}/snapshot", response_model=ReadinessDetail, status_code=201)
def save_snapshot(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    """Recalculate and store an audit snapshot (model version, timestamp, feature values)."""
    ensure_student_access(db, user, student_pk)
    return readiness_service.build_detail(db, student_service.load_student(db, student_pk), persist=True)


@router.get("/students/{student_pk}/history", response_model=List[SnapshotOut])
def history(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    ensure_student_access(db, user, student_pk)
    return snap_repo.history(db, student_pk)
