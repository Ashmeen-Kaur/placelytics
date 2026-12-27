from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class DimensionOut(BaseModel):
    key: str
    label: str
    weight: float
    value: float
    contribution: float
    description: str


class ReadinessOut(BaseModel):
    score: float
    band: str
    dimensions: List[DimensionOut]


class PredictionOut(BaseModel):
    probability: Optional[float]
    label: Optional[str]
    model_version: Optional[str]
    model_name: Optional[str] = None
    available: bool = True
    message: Optional[str] = None


class ContributionOut(BaseModel):
    feature: str
    label: str
    value: Optional[float]
    contribution: float
    direction: str


class ExplanationOut(BaseModel):
    method: str
    is_shap: bool
    unit: str
    base_value: float
    note: Optional[str] = None
    contributions: List[ContributionOut]


class SnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: int
    readiness_score: float
    prediction_probability: float
    prediction_label: str
    model_version: str
    feature_snapshot: Dict
    created_at: datetime


class ReadinessDetail(BaseModel):
    student_id: int
    features: Dict[str, Optional[float]]
    readiness: ReadinessOut
    prediction: PredictionOut
    explanation: Optional[ExplanationOut]
    history: List[SnapshotOut]
    computed_at: datetime
    saved_snapshot_id: Optional[int] = None


class FeaturePredictRequest(BaseModel):
    features: Dict[str, Optional[float]]


class FeaturePredictResponse(BaseModel):
    prediction: PredictionOut
    readiness: ReadinessOut
    explanation: ExplanationOut
