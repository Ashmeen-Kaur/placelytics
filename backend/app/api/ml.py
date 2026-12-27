from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ml.config import FEATURE_COLUMNS
from ml.inference import ModelNotAvailable
from ml.readiness import compute_readiness

from app.api.deps import STAFF, require_roles
from app.core.database import get_db
from app.models import Role
from app.services import model_service
from app.models import User
from app.schemas.readiness import FeaturePredictRequest, FeaturePredictResponse
from app.services import ml_service

router = APIRouter(prefix="/api/ml", tags=["ml"])


@router.get("/health")
def health():
    return {"model_loaded": ml_service.is_available()}


@router.get("/info")
def info(_: User = Depends(require_roles(*STAFF))):
    """Real metrics produced by `python -m ml.training.train`."""
    try:
        return ml_service.model_info()
    except ModelNotAvailable as exc:
        raise HTTPException(503, str(exc))


@router.post("/predict", response_model=FeaturePredictResponse)
def predict(body: FeaturePredictRequest, _: User = Depends(require_roles(*STAFF))):
    unknown = [k for k in body.features if k not in FEATURE_COLUMNS]
    if unknown:
        raise HTTPException(422, f"Unknown features: {unknown}. Expected a subset of {FEATURE_COLUMNS}")
    try:
        pred = ml_service.predict(body.features)
        expl = ml_service.explain(body.features)
    except ModelNotAvailable as exc:
        raise HTTPException(503, str(exc))
    return {"prediction": {**pred, "available": True}, "readiness": compute_readiness(body.features), "explanation": expl}


@router.post("/reload")
def reload_model(_: User = Depends(require_roles(*STAFF))):
    try:
        return {"model_version": ml_service.get_bundle(force_reload=True)["model_version"]}
    except ModelNotAvailable as exc:
        raise HTTPException(503, str(exc))


admin_only = require_roles(Role.ADMIN)


@router.get("/models")
def list_models(db: Session = Depends(get_db), _: User = Depends(admin_only)):
    return model_service.list_versions(db)


@router.post("/models/train", status_code=202)
def train_model(db: Session = Depends(get_db), user: User = Depends(admin_only)):
    """Starts a background training run that produces a CANDIDATE only; the active model is never replaced by training."""
    return model_service.start_training(db, user.id)


@router.post("/models/{version_id}/activate")
def activate_model(version_id: int, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    """Validates the artifact + metrics, swaps it in atomically and reloads. Activating an archived version is a rollback."""
    return model_service.activate(db, version_id)


@router.get("/monitoring")
def monitoring(db: Session = Depends(get_db), _: User = Depends(require_roles(*STAFF))):
    return model_service.monitoring_report(db)
