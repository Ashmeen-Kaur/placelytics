from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

CATEGORY = Literal["DSA", "PYTHON", "SQL", "MACHINE_LEARNING", "APTITUDE", "COMMUNICATION",
                   "TECHNICAL_INTERVIEW", "MOCK_INTERVIEW"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- students ----
class StudentBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=60)
    batch: int = Field(ge=2000, le=2100)
    semester: int = Field(ge=1, le=12)
    cgpa: float = Field(ge=0, le=10)
    resume_score: float = Field(default=0, ge=0, le=100)


class StudentCreate(StudentBase):
    student_id: str = Field(min_length=3, max_length=40)
    email: Optional[str] = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)        # if given, a STUDENT login is created
    password: Optional[str] = Field(default=None, min_length=8, max_length=72)


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department: Optional[str] = Field(default=None, min_length=2, max_length=60)
    batch: Optional[int] = Field(default=None, ge=2000, le=2100)
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    cgpa: Optional[float] = Field(default=None, ge=0, le=10)
    resume_score: Optional[float] = Field(default=None, ge=0, le=100)


class StudentOut(ORM):
    id: int
    user_id: Optional[int]
    student_id: str
    name: str
    department: str
    batch: int
    semester: int
    cgpa: float
    resume_score: float
    profile_completeness: float
    created_at: datetime
    updated_at: datetime


class StudentListItem(StudentOut):
    readiness_score: Optional[float] = None
    prediction_probability: Optional[float] = None
    prediction_label: Optional[str] = None
    readiness_band: Optional[str] = None
    placed: bool = False


# ---- skills ----
class SkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=60)


class SkillUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    category: Optional[str] = Field(default=None, min_length=1, max_length=60)


class SkillOut(ORM):
    id: int
    name: str
    category: str


class StudentSkillUpsert(BaseModel):
    proficiency: float = Field(ge=0, le=100)
    target_level: float = Field(default=70, ge=0, le=100)


class StudentSkillCreate(StudentSkillUpsert):
    skill_id: int


class StudentSkillOut(BaseModel):
    skill_id: int
    skill_name: str
    category: str
    proficiency: float
    target_level: float
    gap: float


# ---- assessments ----
class AssessmentBase(BaseModel):
    assessment_type: str = Field(min_length=2, max_length=40)
    category: CATEGORY
    score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    assessment_date: date


class AssessmentCreate(AssessmentBase):
    student_id: int


class AssessmentUpdate(BaseModel):
    assessment_type: Optional[str] = Field(default=None, min_length=2, max_length=40)
    category: Optional[CATEGORY] = None
    score: Optional[float] = Field(default=None, ge=0)
    max_score: Optional[float] = Field(default=None, gt=0)
    assessment_date: Optional[date] = None


class AssessmentOut(ORM):
    id: int
    student_id: int
    assessment_type: str
    category: str
    score: float
    max_score: float
    assessment_date: date
    percentage: float = 0.0


# ---- projects ----
class ProjectBase(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    technology_stack: str = Field(default="", max_length=300)


class ProjectCreate(ProjectBase):
    student_id: Optional[int] = None  # defaults to the caller's own student record
    quality_score: Optional[float] = Field(default=None, ge=0, le=100)  # staff only; students get a provisional value


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=4000)
    technology_stack: Optional[str] = Field(default=None, max_length=300)
    quality_score: Optional[float] = Field(default=None, ge=0, le=100)  # staff only


class ProjectOut(ORM):
    id: int
    student_id: int
    title: str
    description: str
    technology_stack: str
    quality_score: float


# ---- certifications ----
class CertificationCreate(BaseModel):
    student_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=200)
    issuer: str = Field(default="", max_length=120)
    issue_date: Optional[date] = None


class CertificationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    issuer: Optional[str] = Field(default=None, max_length=120)
    issue_date: Optional[date] = None


class CertificationOut(ORM):
    id: int
    student_id: int
    name: str
    issuer: str
    issue_date: Optional[date]


class StudentFull(BaseModel):
    student: StudentOut
    skills: List[StudentSkillOut]
    assessments: List[AssessmentOut]
    projects: List[ProjectOut]
    certifications: List[CertificationOut]


# ---- quick add (live demo / walk-in registration): profile + scores + skills in ONE transaction ----
class QuickSkill(BaseModel):
    skill_id: int
    proficiency: float = Field(ge=0, le=100)
    target_level: float = Field(default=75, ge=0, le=100)


class QuickAddRequest(StudentCreate):
    scores: Dict[CATEGORY, float] = Field(default_factory=dict, description="Assessment percentage (0-100) per category")
    assessment_date: Optional[date] = None
    skills: List[QuickSkill] = Field(default_factory=list, max_length=40)


class QuickAddResult(BaseModel):
    student: StudentOut
    readiness: "ReadinessDetail"
    company_fit: "List[CompanyFit]"
    recommendations: List[Dict[str, Any]]
    login_created: bool
    assessments_created: int
    skills_added: int


from app.schemas.company import CompanyFit  # noqa: E402
from app.schemas.readiness import ReadinessDetail  # noqa: E402

QuickAddResult.model_rebuild()
