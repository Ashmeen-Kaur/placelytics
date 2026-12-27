"""SQLAlchemy models for Placelytics."""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role:
    ADMIN = "ADMIN"
    TPO = "TPO"
    STUDENT = "STUDENT"
    FACULTY = "FACULTY"
    ALL = (ADMIN, TPO, STUDENT, FACULTY)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    student: Mapped[Optional["Student"]] = relationship(back_populates="user", uselist=False)
    __table_args__ = (CheckConstraint("role IN ('ADMIN','TPO','STUDENT','FACULTY')", name="ck_users_role"),)


class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    student_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # roll / registration number
    name: Mapped[str] = mapped_column(String(120))
    department: Mapped[str] = mapped_column(String(60), index=True)
    batch: Mapped[int] = mapped_column(Integer, index=True)
    semester: Mapped[int] = mapped_column(Integer)
    cgpa: Mapped[float] = mapped_column(Float)
    resume_score: Mapped[float] = mapped_column(Float, default=0.0)  # 0 = no resume; populated by resume analysis in Phase 2
    profile_completeness: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[Optional[User]] = relationship(back_populates="student")
    skills: Mapped[List["StudentSkill"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    assessments: Mapped[List["Assessment"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    projects: Mapped[List["Project"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    certifications: Mapped[List["Certification"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    applications: Mapped[List["CompanyApplication"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    placements: Mapped[List["Placement"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    snapshots: Mapped[List["ReadinessSnapshot"]] = relationship(back_populates="student", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("cgpa >= 0 AND cgpa <= 10", name="ck_students_cgpa"),
        CheckConstraint("semester >= 1 AND semester <= 12", name="ck_students_semester"),
        Index("ix_students_dept_batch", "department", "batch"),
    )


class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(60))


class StudentSkill(Base):
    __tablename__ = "student_skills"
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    proficiency: Mapped[float] = mapped_column(Float, default=0.0)   # 0-100
    target_level: Mapped[float] = mapped_column(Float, default=70.0)  # 0-100

    student: Mapped[Student] = relationship(back_populates="skills")
    skill: Mapped[Skill] = relationship()
    __table_args__ = (
        CheckConstraint("proficiency >= 0 AND proficiency <= 100", name="ck_ss_proficiency"),
        CheckConstraint("target_level >= 0 AND target_level <= 100", name="ck_ss_target"),
    )


class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    assessment_type: Mapped[str] = mapped_column(String(40))
    category: Mapped[str] = mapped_column(String(30), index=True)  # DSA, PYTHON, SQL, ...
    score: Mapped[float] = mapped_column(Float)
    max_score: Mapped[float] = mapped_column(Float)
    assessment_date: Mapped[date] = mapped_column(Date, index=True)

    student: Mapped[Student] = relationship(back_populates="assessments")
    __table_args__ = (
        CheckConstraint("max_score > 0", name="ck_assess_max"),
        CheckConstraint("score >= 0 AND score <= max_score", name="ck_assess_score"),
    )


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    technology_stack: Mapped[str] = mapped_column(String(300), default="")
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)  # 0-100, evaluator-assigned

    student: Mapped[Student] = relationship(back_populates="projects")
    __table_args__ = (CheckConstraint("quality_score >= 0 AND quality_score <= 100", name="ck_proj_quality"),)


class Certification(Base):
    __tablename__ = "certifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str] = mapped_column(String(120), default="")
    issue_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    student: Mapped[Student] = relationship(back_populates="certifications")


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    industry: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(160))
    minimum_cgpa: Mapped[float] = mapped_column(Float, default=0.0)
    minimum_readiness: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")  # 0-100; 0 = no requirement
    scoring_weights: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)              # per-company override of match weights
    required_skills: Mapped[list] = mapped_column(JSON, default=list)   # list of skill names
    preferred_skills: Mapped[list] = mapped_column(JSON, default=list)
    description: Mapped[str] = mapped_column(Text, default="")

    applications: Mapped[List["CompanyApplication"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    placements: Mapped[List["Placement"]] = relationship(back_populates="company")
    __table_args__ = (CheckConstraint("minimum_cgpa >= 0 AND minimum_cgpa <= 10", name="ck_company_cgpa"),)


class CompanyApplication(Base):
    __tablename__ = "company_applications"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="APPLIED")  # APPLIED/SHORTLISTED/SELECTED/REJECTED
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    student: Mapped[Student] = relationship(back_populates="applications")
    company: Mapped[Company] = relationship(back_populates="applications")
    __table_args__ = (UniqueConstraint("student_id", "company_id", name="uq_application_student_company"),)


class Placement(Base):
    """Historical outcome. Post-outcome data: NEVER used as an ML feature (leakage)."""
    __tablename__ = "placements"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), unique=True, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), index=True)
    role: Mapped[str] = mapped_column(String(160))
    package: Mapped[float] = mapped_column(Float)  # LPA
    placement_date: Mapped[date] = mapped_column(Date)

    student: Mapped[Student] = relationship(back_populates="placements")
    company: Mapped[Company] = relationship(back_populates="placements")


class ReadinessSnapshot(Base):
    """Audit record: every stored prediction keeps model version, timestamp and feature values."""
    __tablename__ = "readiness_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    readiness_score: Mapped[float] = mapped_column(Float)
    prediction_probability: Mapped[float] = mapped_column(Float)
    prediction_label: Mapped[str] = mapped_column(String(40))
    model_version: Mapped[str] = mapped_column(String(80))
    feature_snapshot: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    student: Mapped[Student] = relationship(back_populates="snapshots")
    __table_args__ = (Index("ix_snapshots_student_created", "student_id", "created_at"),)
