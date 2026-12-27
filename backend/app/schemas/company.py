from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CompanyBase(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(min_length=2, max_length=100)
    role: str = Field(min_length=2, max_length=160)
    minimum_cgpa: float = Field(default=0, ge=0, le=10)
    minimum_readiness: float = Field(default=0, ge=0, le=100)
    scoring_weights: Optional[Dict[str, float]] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    description: str = Field(default="", max_length=4000)


class CompanyCreate(CompanyBase):
    pass


class CompanyUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry: Optional[str] = Field(default=None, min_length=2, max_length=100)
    role: Optional[str] = Field(default=None, min_length=2, max_length=160)
    minimum_cgpa: Optional[float] = Field(default=None, ge=0, le=10)
    minimum_readiness: Optional[float] = Field(default=None, ge=0, le=100)
    scoring_weights: Optional[Dict[str, float]] = None
    required_skills: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    description: Optional[str] = Field(default=None, max_length=4000)


class CompanyOut(CompanyBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class MatchResult(BaseModel):
    student_id: int
    student_code: str
    student_name: str
    department: str
    batch: int
    cgpa: float
    eligible: bool
    cgpa_ok: bool
    required_matched: List[str]
    required_missing: List[str]
    preferred_matched: List[str]
    required_ratio: float
    preferred_ratio: float
    skill_match: float          # 0-100
    assessment_readiness: float = 0.0
    project_relevance: float = 0.0
    meets_readiness: bool = True
    minimum_readiness: float = 0.0
    readiness_score: Optional[float]
    overall_match: float        # 0-100
    rank: Optional[int] = None
    breakdown: Dict[str, Dict[str, float]] = {}
    reasons: List[str]
    improvements: List[str] = []


class CompanyFit(BaseModel):
    company: CompanyOut
    match: MatchResult


class MatchList(BaseModel):
    company: CompanyOut
    total_candidates: int
    eligible_count: int
    weights: Dict[str, float]
    matches: List[MatchResult]


class OutcomeUpdate(BaseModel):
    status: str = Field(pattern="^(APPLIED|SHORTLISTED|INTERVIEW|SELECTED|REJECTED)$")


class OutcomeOut(BaseModel):
    student_id: int
    student_name: str
    student_code: str
    status: str
    applied_at: str
