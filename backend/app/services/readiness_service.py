"""Readiness + prediction + explanation orchestration (with audit snapshots)."""
import logging
from datetime import datetime, timezone
from typing import Dict, Optional

from sqlalchemy.orm import Session

from ml.features import compute_features
from ml.inference import ModelNotAvailable
from ml.readiness import compute_readiness

from app.models import ReadinessSnapshot, Student
from app.repositories import snapshots as snap_repo
from app.services import ml_service, student_service

log = logging.getLogger("placelytics.readiness")


def _clean(features: Dict) -> Dict:
    out = {}
    for k, v in features.items():
        out[k] = None if v is None or v != v else float(v)
    return out


def build_detail(db: Session, student: Student, persist: bool = False) -> Dict:
    """Compute features -> readiness -> ML prediction -> explanation. Optionally store an audit snapshot."""
    features = _clean(compute_features(student_service.student_profile(student)))
    readiness = compute_readiness(features)
    prediction: Dict = {"probability": None, "label": None, "model_version": None, "available": False}
    explanation: Optional[Dict] = None
    try:
        p = ml_service.predict(features)
        prediction = {**p, "available": True}
        explanation = ml_service.explain(features)
    except ModelNotAvailable as exc:
        prediction["message"] = str(exc)

    snapshot_id = None
    if persist:
        student.profile_completeness = features["profile_completeness"]
        if prediction["available"]:
            snap = ReadinessSnapshot(student_id=student.id, readiness_score=readiness["score"],
                                     prediction_probability=prediction["probability"],
                                     prediction_label=prediction["label"], model_version=prediction["model_version"],
                                     feature_snapshot=features, created_at=datetime.now(timezone.utc))
            db.add(snap)
        db.commit()
        if prediction["available"]:
            db.refresh(snap)
            snapshot_id = snap.id
    history = snap_repo.history(db, student.id)
    return {"student_id": student.id, "features": features, "readiness": readiness, "prediction": prediction,
            "explanation": explanation, "history": history, "computed_at": datetime.now(timezone.utc),
            "saved_snapshot_id": snapshot_id}


def refresh_after_change(db: Session, student_pk: int) -> None:
    """Best-effort: keep completeness current and store a new snapshot after student data changes."""
    try:
        student = student_service.load_student(db, student_pk)
        build_detail(db, student, persist=True)
    except Exception as exc:  # never fail the user's request because of a refresh problem
        db.rollback()
        log.warning("Readiness refresh failed for student %s: %s", student_pk, exc)
