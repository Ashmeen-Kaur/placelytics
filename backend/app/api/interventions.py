from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, STAFF, require_roles
from app.core.database import get_db
from app.models import Intervention, User
from app.schemas.common import Message
from app.schemas.student import CATEGORY
from app.services import data_io_service, intervention_service as svc

router = APIRouter(prefix="/api/interventions", tags=["interventions"])
staff = require_roles(*STAFF)


class InterventionCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=2000)
    skill_category: CATEGORY
    department: Optional[str] = Field(default=None, max_length=60)
    start_date: date
    end_date: date


class ParticipantIn(BaseModel):
    student_id: int
    completed: bool = False
    attendance_pct: Optional[float] = Field(default=None, ge=0, le=100)


@router.get("")
def list_interventions(db: Session = Depends(get_db), _: User = Depends(staff)):
    return svc.list_all(db)


@router.get("/analytics")
def analytics(department: Optional[str] = None, skill: Optional[str] = None, batch: Optional[int] = None, start: Optional[date] = None,
              end: Optional[date] = None, db: Session = Depends(get_db), _: User = Depends(staff)):
    return svc.analytics(db, department, skill, batch, start, end)


@router.get("/export.csv")
def export_csv(department: Optional[str] = None, skill: Optional[str] = None, batch: Optional[int] = None, start: Optional[date] = None,
               end: Optional[date] = None, db: Session = Depends(get_db), _: User = Depends(staff)):
    body = data_io_service.export_interventions(db, department=department, skill=skill, batch=batch, start=start, end=end)
    return Response(body, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="intervention_analytics.csv"'})


@router.post("", status_code=201)
def create(body: InterventionCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*MANAGERS))):
    if body.end_date < body.start_date:
        raise HTTPException(422, "end_date cannot be before start_date")
    iv = svc.create(db, user.id, body.model_dump())
    return svc.detail(db, iv.id)


@router.get("/{iv_id}")
def get_one(iv_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    return svc.detail(db, iv_id)


@router.post("/{iv_id}/participants")
def add_participants(iv_id: int, body: List[ParticipantIn], db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    added = svc.add_participants(db, iv_id, [p.model_dump() for p in body[:500]])
    return {"added": added, **svc.detail(db, iv_id)}


@router.post("/{iv_id}/auto-link")
def auto_link(iv_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    return {"linked": svc.auto_link(db, svc.load(db, iv_id))}


@router.delete("/{iv_id}", response_model=Message)
def delete(iv_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    iv = db.get(Intervention, iv_id)
    if not iv:
        raise HTTPException(404, "Intervention not found")
    db.delete(iv)
    db.commit()
    return Message(detail="Intervention deleted")
