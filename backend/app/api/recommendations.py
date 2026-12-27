from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import STAFF, ensure_student_access, require_roles
from app.core.database import get_db
from app.models import Recommendation, Role, User
from app.services import recommendation_service as svc

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])
ALLOWED = (*STAFF, Role.STUDENT)


class StatusUpdate(BaseModel):
    status: str = Field(pattern="^(OPEN|IN_PROGRESS|COMPLETED|DISMISSED)$")


@router.get("/students/{student_pk}")
def list_recommendations(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    ensure_student_access(db, user, student_pk)
    recs = svc.list_for_student(db, student_pk)
    if not recs:
        recs = svc.refresh(db, student_pk)       # first visit: generate from the student's real data
    return {"items": recs, "summary": svc.summary(db, student_pk)}


@router.post("/students/{student_pk}/generate")
def regenerate(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    ensure_student_access(db, user, student_pk)
    recs = svc.refresh(db, student_pk)
    return {"items": recs, "summary": svc.summary(db, student_pk)}


@router.patch("/{rec_id}")
def update_status(rec_id: int, body: StatusUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    row = db.get(Recommendation, rec_id)
    if not row:
        raise HTTPException(404, "Recommendation not found")
    ensure_student_access(db, user, row.student_id)
    return svc.set_status(db, rec_id, body.status, None)
