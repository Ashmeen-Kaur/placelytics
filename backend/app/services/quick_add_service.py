"""Add a student together with assessment scores and skills in a single transaction, then return the full analysis."""
from datetime import date
from typing import Dict

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Assessment, Role, Skill, Student, StudentSkill, User
from app.schemas.student import QuickAddRequest
from app.services import company_service, readiness_service, recommendation_service, student_service


def quick_add(db: Session, body: QuickAddRequest) -> Dict:
    for cat, score in body.scores.items():
        if not 0 <= score <= 100:
            raise HTTPException(422, f"Score for {cat} must be between 0 and 100")
    if db.scalar(select(Student.id).where(Student.student_id == body.student_id)):
        raise HTTPException(409, "A student with this student_id already exists")
    skill_ids = {s.skill_id for s in body.skills}
    if skill_ids:
        known = set(db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids))))
        if skill_ids - known:
            raise HTTPException(422, f"Unknown skill id(s): {sorted(skill_ids - known)}")
    email = body.email.lower() if body.email else None
    if email:
        if not body.password:
            raise HTTPException(422, "password is required when email is provided")
        if db.scalar(select(User.id).where(User.email == email)):
            raise HTTPException(409, "A user with this email already exists")
    try:
        user = None
        if email:
            user = User(name=body.name, email=email, hashed_password=hash_password(body.password), role=Role.STUDENT)
            db.add(user)
            db.flush()
        student = Student(user_id=user.id if user else None, student_id=body.student_id, name=body.name, department=body.department,
                          batch=body.batch, semester=body.semester, cgpa=body.cgpa, resume_score=body.resume_score)
        db.add(student)
        db.flush()
        when = body.assessment_date or date.today()
        for cat, score in body.scores.items():
            db.add(Assessment(student_id=student.id, assessment_type="LIVE_ENTRY", category=cat, score=round(score, 1), max_score=100.0,
                              assessment_date=when))
        seen = set()
        for sk in body.skills:
            if sk.skill_id in seen:
                continue
            seen.add(sk.skill_id)
            db.add(StudentSkill(student_id=student.id, skill_id=sk.skill_id, proficiency=sk.proficiency, target_level=sk.target_level))
        db.commit()                      # student, login, scores and skills are saved together or not at all
    except Exception:
        db.rollback()
        raise
    student = student_service.load_student(db, student.id)
    student_service.refresh_completeness(db, student)
    db.commit()
    detail = readiness_service.build_detail(db, student, persist=True)          # stores the audit snapshot too
    fit = company_service.fit_for_student(db, student, detail["readiness"]["score"])[:5]
    recs = [r for r in recommendation_service.refresh(db, student.id) if r["status"] in ("OPEN", "IN_PROGRESS")][:4]
    return {"student": student, "readiness": detail, "company_fit": fit, "recommendations": recs, "login_created": user is not None,
            "assessments_created": len(body.scores), "skills_added": len(seen)}
