from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import STAFF, ensure_student_access, own_student_pk, require_roles
from app.core.database import get_db
from app.models import Project, Role, User
from app.schemas.common import Message
from app.schemas.student import ProjectCreate, ProjectOut, ProjectUpdate
from app.services import readiness_service

router = APIRouter(prefix="/api/projects", tags=["projects"])
PROVISIONAL_QUALITY = 40.0   # students cannot grade themselves; staff review replaces this value


def _resolve_student(db: Session, user: User, student_id: Optional[int]) -> int:
    if user.role == Role.STUDENT:
        pk = own_student_pk(db, user)
        if pk is None:
            raise HTTPException(404, "No student profile is linked to this account")
        return pk
    if student_id is None:
        raise HTTPException(422, "student_id is required")
    ensure_student_access(db, user, student_id)
    return student_id


@router.get("", response_model=List[ProjectOut])
def list_projects(student_id: Optional[int] = None, db: Session = Depends(get_db),
                  user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    pk = _resolve_student(db, user, student_id)
    return list(db.scalars(select(Project).where(Project.student_id == pk).order_by(Project.id)))


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    pk = _resolve_student(db, user, body.student_id)
    quality = body.quality_score if (user.role != Role.STUDENT and body.quality_score is not None) else PROVISIONAL_QUALITY
    p = Project(student_id=pk, title=body.title, description=body.description, technology_stack=body.technology_stack,
                quality_score=quality)
    db.add(p)
    db.commit()
    db.refresh(p)
    readiness_service.refresh_after_change(db, pk)
    return p


def _owned(db: Session, user: User, project_id: int) -> Project:
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    ensure_student_access(db, user, p.student_id)
    return p


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectUpdate, db: Session = Depends(get_db),
                   user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    p = _owned(db, user, project_id)
    data = body.model_dump(exclude_unset=True)
    if user.role == Role.STUDENT:
        data.pop("quality_score", None)   # only staff grade projects
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    readiness_service.refresh_after_change(db, p.student_id)
    return p


@router.delete("/{project_id}", response_model=Message)
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    p = _owned(db, user, project_id)
    sid = p.student_id
    db.delete(p)
    db.commit()
    readiness_service.refresh_after_change(db, sid)
    return Message(detail="Project deleted")
