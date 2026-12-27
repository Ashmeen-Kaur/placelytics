from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import MANAGERS, STAFF, ensure_student_access, get_current_user, require_roles
from app.core.database import get_db
from app.models import Role, Skill, Student, StudentSkill, User
from app.schemas.common import Message
from app.schemas.student import (SkillCreate, SkillOut, SkillUpdate, StudentSkillCreate, StudentSkillOut,
                                 StudentSkillUpsert)
from app.services import readiness_service, student_service

router = APIRouter(prefix="/api/skills", tags=["skills"])


def skill_rows(student: Student) -> List[StudentSkillOut]:
    rows = [StudentSkillOut(skill_id=s.skill_id, skill_name=s.skill.name, category=s.skill.category,
                            proficiency=s.proficiency, target_level=s.target_level,
                            gap=round(max(0.0, s.target_level - s.proficiency), 1)) for s in student.skills]
    rows.sort(key=lambda r: (-r.gap, r.skill_name))
    return rows


# ---- skill catalogue ----
@router.get("", response_model=List[SkillOut])
def list_skills(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return list(db.scalars(select(Skill).order_by(Skill.category, Skill.name)))


@router.post("", response_model=SkillOut, status_code=201)
def create_skill(body: SkillCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    if db.scalar(select(Skill).where(Skill.name == body.name)):
        raise HTTPException(409, "Skill already exists")
    skill = Skill(**body.model_dump())
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return skill


@router.patch("/{skill_id}", response_model=SkillOut)
def update_skill(skill_id: int, body: SkillUpdate, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    skill = db.get(Skill, skill_id)
    if not skill:
        raise HTTPException(404, "Skill not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(skill, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another skill already uses this name")
    db.refresh(skill)
    return skill


@router.delete("/{skill_id}", response_model=Message)
def delete_skill(skill_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    skill = db.get(Skill, skill_id)
    if not skill:
        raise HTTPException(404, "Skill not found")
    db.delete(skill)
    db.commit()
    return Message(detail="Skill deleted")


# ---- a student's skills ----
@router.get("/students/{student_pk}", response_model=List[StudentSkillOut])
def student_skills(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    ensure_student_access(db, user, student_pk)
    return skill_rows(student_service.load_student(db, student_pk))


@router.get("/students/{student_pk}/gaps", response_model=List[StudentSkillOut])
def student_gaps(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    ensure_student_access(db, user, student_pk)
    return [r for r in skill_rows(student_service.load_student(db, student_pk)) if r.gap > 0]


@router.post("/students/{student_pk}", response_model=StudentSkillOut, status_code=201)
def add_student_skill(student_pk: int, body: StudentSkillCreate, db: Session = Depends(get_db),
                      user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    ensure_student_access(db, user, student_pk)
    if not db.get(Skill, body.skill_id):
        raise HTTPException(404, "Skill not found")
    if db.get(StudentSkill, (student_pk, body.skill_id)):
        raise HTTPException(409, "Student already has this skill; use PUT to update it")
    db.add(StudentSkill(student_id=student_pk, skill_id=body.skill_id, proficiency=body.proficiency,
                        target_level=body.target_level))
    db.commit()
    readiness_service.refresh_after_change(db, student_pk)
    return _one(db, student_pk, body.skill_id)


@router.put("/students/{student_pk}/{skill_id}", response_model=StudentSkillOut)
def upsert_student_skill(student_pk: int, skill_id: int, body: StudentSkillUpsert, db: Session = Depends(get_db),
                         user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    ensure_student_access(db, user, student_pk)
    if not db.get(Skill, skill_id):
        raise HTTPException(404, "Skill not found")
    row = db.get(StudentSkill, (student_pk, skill_id))
    if row:
        row.proficiency, row.target_level = body.proficiency, body.target_level
    else:
        db.add(StudentSkill(student_id=student_pk, skill_id=skill_id, proficiency=body.proficiency,
                            target_level=body.target_level))
    db.commit()
    readiness_service.refresh_after_change(db, student_pk)
    return _one(db, student_pk, skill_id)


@router.delete("/students/{student_pk}/{skill_id}", response_model=Message)
def delete_student_skill(student_pk: int, skill_id: int, db: Session = Depends(get_db),
                         user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    ensure_student_access(db, user, student_pk)
    row = db.get(StudentSkill, (student_pk, skill_id))
    if not row:
        raise HTTPException(404, "Student skill not found")
    db.delete(row)
    db.commit()
    readiness_service.refresh_after_change(db, student_pk)
    return Message(detail="Skill removed")


def _one(db: Session, student_pk: int, skill_id: int) -> StudentSkillOut:
    row = db.scalars(select(StudentSkill).where(StudentSkill.student_id == student_pk, StudentSkill.skill_id == skill_id)
                     .options(selectinload(StudentSkill.skill))).one()
    return StudentSkillOut(skill_id=row.skill_id, skill_name=row.skill.name, category=row.skill.category,
                           proficiency=row.proficiency, target_level=row.target_level,
                           gap=round(max(0.0, row.target_level - row.proficiency), 1))
