"""Student business logic: profile building, access checks, listing and creation."""
from datetime import datetime, timezone
from math import ceil
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ml.features import compute_features
from ml.readiness import band as readiness_band

from app.core.security import hash_password
from app.models import Placement, Role, Student, StudentSkill, User
from app.repositories.snapshots import latest_join
from app.schemas.student import StudentCreate


def load_student(db: Session, student_pk: int) -> Student:
    stmt = (select(Student).where(Student.id == student_pk).options(
        selectinload(Student.skills).selectinload(StudentSkill.skill), selectinload(Student.assessments),
        selectinload(Student.projects), selectinload(Student.certifications)))
    student = db.scalars(stmt).first()
    if not student:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found")
    return student


def student_profile(student: Student) -> Dict:
    """Convert ORM objects into the plain-dict profile consumed by ml.features."""
    return {
        "cgpa": student.cgpa,
        "resume_score": student.resume_score or 0.0,
        "assessments": [{"category": a.category, "score": a.score, "max_score": a.max_score, "date": a.assessment_date}
                        for a in student.assessments],
        "projects": [{"quality_score": p.quality_score} for p in student.projects],
        "certification_count": len(student.certifications),
        "skills": [{"name": s.skill.name, "proficiency": s.proficiency} for s in student.skills],
    }


def refresh_completeness(db: Session, student: Student) -> float:
    feats = compute_features(student_profile(student))
    student.profile_completeness = feats["profile_completeness"]
    student.updated_at = datetime.now(timezone.utc)
    db.add(student)
    return student.profile_completeness


def create_student(db: Session, data: StudentCreate) -> Student:
    if db.scalar(select(Student).where(Student.student_id == data.student_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A student with this student_id already exists")
    user = None
    if data.email:
        if not data.password:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "password is required when email is provided")
        if db.scalar(select(User).where(User.email == data.email.lower())):
            raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email already exists")
        user = User(name=data.name, email=data.email.lower(), hashed_password=hash_password(data.password),
                    role=Role.STUDENT)
        db.add(user)
        db.flush()
    student = Student(user_id=user.id if user else None, student_id=data.student_id, name=data.name,
                      department=data.department, batch=data.batch, semester=data.semester, cgpa=data.cgpa,
                      resume_score=data.resume_score)
    db.add(student)
    db.flush()
    db.refresh(student)
    refresh_completeness(db, student)
    db.commit()
    db.refresh(student)
    return student


def list_students(db: Session, *, search: Optional[str] = None, department: Optional[str] = None,
                  batch: Optional[int] = None, band: Optional[str] = None, min_readiness: Optional[float] = None,
                  max_readiness: Optional[float] = None, placed: Optional[bool] = None, sort: str = "name",
                  order: str = "asc", page: int = 1, page_size: int = 20) -> Tuple[List[Dict], int]:
    mx, snap = latest_join()
    filters = []
    if search:
        like = f"%{search.strip()}%"
        filters.append(or_(Student.name.ilike(like), Student.student_id.ilike(like)))
    if department:
        filters.append(Student.department == department)
    if batch:
        filters.append(Student.batch == batch)
    if min_readiness is not None:
        filters.append(snap.readiness_score >= min_readiness)
    if max_readiness is not None:
        filters.append(snap.readiness_score < max_readiness)
    if band == "Placement Ready":
        filters.append(snap.readiness_score >= 75)
    elif band == "Developing":
        filters.append(and_(snap.readiness_score >= 50, snap.readiness_score < 75))
    elif band == "Needs Support":
        filters.append(snap.readiness_score < 50)
    if placed is True:
        filters.append(Student.id.in_(select(Placement.student_id)))
    elif placed is False:
        filters.append(Student.id.not_in(select(Placement.student_id)))

    def joined(stmt):
        return (stmt.select_from(Student).outerjoin(mx, mx.c.sid == Student.id)
                .outerjoin(snap, and_(snap.student_id == Student.id, snap.created_at == mx.c.mx)))

    total = db.scalar(joined(select(func.count(Student.id))).where(*filters)) or 0
    sort_cols = {"name": Student.name, "student_id": Student.student_id, "department": Student.department,
                 "batch": Student.batch, "cgpa": Student.cgpa, "readiness": snap.readiness_score,
                 "probability": snap.prediction_probability}
    col = sort_cols.get(sort, Student.name)
    col = col.desc() if order == "desc" else col.asc()
    stmt = joined(select(Student, snap)).where(*filters).order_by(col, Student.id).offset((page - 1) * page_size).limit(page_size)
    rows = db.execute(stmt).all()
    placed_ids = set(db.scalars(select(Placement.student_id).where(Placement.student_id.in_([r[0].id for r in rows]))))
    items = []
    for st, sn in rows:
        item = {c.name: getattr(st, c.name) for c in Student.__table__.columns}
        item.update(readiness_score=sn.readiness_score if sn else None,
                    prediction_probability=sn.prediction_probability if sn else None,
                    prediction_label=sn.prediction_label if sn else None,
                    readiness_band=readiness_band(sn.readiness_score) if sn else None,
                    placed=st.id in placed_ids)
        items.append(item)
    return items, total


def pages(total: int, page_size: int) -> int:
    return max(1, ceil(total / page_size)) if page_size else 1
