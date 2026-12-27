"""Model registry, controlled training jobs, validated activation / rollback and monitoring."""
import json
import logging
import shutil
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ml import monitoring
from ml.jsonsafe import json_safe
from ml.config import FEATURE_COLUMNS
from ml.training import train as trainer

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import ModelVersion, Placement, Student
from app.repositories.snapshots import latest_snapshot_map
from app.services import ml_service

log = logging.getLogger("placelytics.models")


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def out(m: ModelVersion) -> Dict:
    met = m.metrics or {}
    sel = met.get("models", {}).get(met.get("selected_model", ""), {})
    summary = None
    if met:
        summary = {"validation_roc_auc": sel.get("validation", {}).get("roc_auc"), "test": sel.get("test"),
                   "cv_roc_auc_mean": sel.get("cv_roc_auc_mean"), "baseline_test": met.get("baseline", {}).get("test"),
                   "dataset": met.get("dataset"),
                   "all_models": {k: {"val_auc": v["validation"]["roc_auc"], "test_auc": v["test"]["roc_auc"], "test_accuracy": v["test"]["accuracy"]}
                                  for k, v in met.get("models", {}).items()}}
    return {"id": m.id, "version": m.version, "algorithm": m.algorithm, "status": m.status, "trained_at": _aware(m.trained_at).isoformat(),
            "activated_at": _aware(m.activated_at).isoformat() if m.activated_at else None, "dataset_fingerprint": m.dataset_fingerprint,
            "features": m.features, "params": m.params, "error": m.error, "metrics": summary}


def ensure_registered(db: Session) -> None:
    """Register the model already active on disk (e.g. trained from the command line) the first time."""
    if db.scalar(select(ModelVersion.id).limit(1)) is not None or not Path(settings.METRICS_PATH).exists():
        return
    met = json_safe(json.loads(Path(settings.METRICS_PATH).read_text(encoding="utf-8")))
    art = Path(settings.MODEL_PATH).parent / "versions" / met["model_version"] / "model.joblib"
    db.add(ModelVersion(version=met["model_version"], algorithm=met["selected_model"], status="active",
                        trained_at=datetime.fromisoformat(met["trained_at"]), activated_at=datetime.now(timezone.utc),
                        dataset_fingerprint=met.get("dataset", {}).get("fingerprint", ""), features=met["dataset"]["features"],
                        params=met["models"][met["selected_model"]].get("params", {}), metrics=met,
                        artifact_path=str(art if art.exists() else settings.MODEL_PATH), metrics_path=str(settings.METRICS_PATH)))
    db.commit()


def list_versions(db: Session) -> List[Dict]:
    ensure_registered(db)
    return [out(m) for m in db.scalars(select(ModelVersion).order_by(ModelVersion.trained_at.desc()))]


def _job(version_id: int) -> None:
    """Background training run. Writes ONLY a candidate artifact; the active model is never touched here."""
    with SessionLocal() as db:
        row = db.get(ModelVersion, version_id)
        try:
            res = trainer.train_candidate()
            ok, problems = trainer.validate_artifact(res["artifact_path"], res["metrics"])
            row.version, row.algorithm = res["version"], res["algorithm"]
            row.dataset_fingerprint, row.features, row.params = res["dataset_fingerprint"], res["features"], json_safe(res["params"])
            row.metrics, row.artifact_path, row.metrics_path = json_safe(res["metrics"]), res["artifact_path"], res["metrics_path"]
            row.trained_at = datetime.fromisoformat(res["metrics"]["trained_at"])
            row.status, row.error = ("candidate", None) if ok else ("failed", "Validation failed: " + "; ".join(problems))
        except Exception as exc:
            log.exception("Training failed")
            row.status, row.error = "failed", f"{exc.__class__.__name__}: {exc}"[:500]
        db.commit()


def start_training(db: Session, user_id: int) -> Dict:
    ensure_registered(db)
    running = db.scalar(select(ModelVersion).where(ModelVersion.status == "training"))
    if running and _aware(running.trained_at) > datetime.now(timezone.utc) - timedelta(minutes=30):
        raise HTTPException(409, "A training run is already in progress.")
    if running:
        running.status, running.error = "failed", "Training job did not finish (timed out)."
    row = ModelVersion(version=f"pending-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}", status="training", created_by=user_id)
    db.add(row)
    db.commit()
    threading.Thread(target=_job, args=(row.id,), daemon=True).start()
    return out(row)


def activate(db: Session, version_id: int) -> Dict:
    """Validate -> atomically swap -> reload. Any failure restores the previous active model. Also used for rollback."""
    row = db.get(ModelVersion, version_id)
    if not row:
        raise HTTPException(404, "Model version not found")
    if row.status not in ("candidate", "archived", "active"):
        raise HTTPException(409, f"A model with status '{row.status}' cannot be activated.")
    ok, problems = trainer.validate_artifact(row.artifact_path, row.metrics)
    if not ok:
        raise HTTPException(422, "Activation refused: " + "; ".join(problems))
    mp, jp = Path(settings.MODEL_PATH), Path(settings.METRICS_PATH)
    backups = []
    for p in (mp, jp):
        if p.exists():
            shutil.copyfile(p, str(p) + ".bak")
            backups.append(p)
    try:
        trainer.promote_to_active(row.artifact_path, row.metrics_path, mp, jp)
        ml_service.get_bundle(force_reload=True)
    except Exception as exc:
        for p in backups:
            shutil.copyfile(str(p) + ".bak", p)
        try:
            ml_service.get_bundle(force_reload=True)
        except Exception:
            pass
        raise HTTPException(500, f"Activation failed and the previous model was restored: {exc.__class__.__name__}")
    for m in db.scalars(select(ModelVersion).where(ModelVersion.status == "active", ModelVersion.id != row.id)):
        m.status = "archived"
    row.status, row.activated_at = "active", datetime.now(timezone.utc)
    db.commit()
    return out(row)


def monitoring_report(db: Session) -> Dict:
    ensure_registered(db)
    active = db.scalar(select(ModelVersion).where(ModelVersion.status == "active"))
    try:
        bundle = ml_service.get_bundle()
    except Exception as exc:
        return {"status": "no_model", "overall_status": "no_model", "message": str(exc)}
    ref = bundle.get("reference_features")
    studs = {s.id: s for s in db.scalars(select(Student))}
    snaps = latest_snapshot_map(db)
    cur_ids = [i for i, st in studs.items() if st.batch > settings.HISTORICAL_BATCH_MAX and i in snaps]
    cur = pd.DataFrame([{c: snaps[i].feature_snapshot.get(c) for c in FEATURE_COLUMNS} for i in cur_ids], columns=FEATURE_COLUMNS)
    report = {"active_version": active.version if active else bundle["model_version"],
              "last_trained": _aware(active.trained_at).isoformat() if active else None, "model_in_memory": bundle["model_version"],
              "current_rows": len(cur),
              "thresholds": {"psi_moderate": monitoring.PSI_MODERATE, "psi_significant": monitoring.PSI_SIGNIFICANT,
                             "ks_alpha": monitoring.KS_ALPHA, "min_rows": monitoring.MIN_ROWS},
              "input_quality": monitoring.input_quality(cur) if len(cur) else {"rows": 0, "issues": [], "status": "insufficient_data"},
              "feature_drift": monitoring.feature_drift(ref, cur) if ref is not None else {"status": "unknown", "features": []}}
    if ref is not None:
        ref_probs = bundle["pipeline"].predict_proba(ref[FEATURE_COLUMNS])[:, 1]
        report["prediction_drift"] = monitoring.prediction_drift(ref_probs, [snaps[i].prediction_probability for i in cur_ids])
    hist = [i for i, st in studs.items() if st.batch <= settings.HISTORICAL_BATCH_MAX and i in snaps]
    placed = set(db.scalars(select(Placement.student_id)))
    gt = monitoring.ground_truth_performance([1 if i in placed else 0 for i in hist], [snaps[i].prediction_probability for i in hist])
    gt["caveat"] = ("In the demo these historical students overlap the model's training data, so this figure is optimistic. "
                    "For real use, evaluate only on outcomes recorded AFTER training.")
    report["ground_truth_performance"] = gt
    states = [report["feature_drift"].get("status"), report.get("prediction_drift", {}).get("status")]
    report["overall_status"] = ("attention" if "significant" in states or report["input_quality"]["status"] == "attention"
                                else "insufficient_data" if all(s in ("insufficient_data", "unknown", None) for s in states) else "stable")
    report["note"] = "Drift flags prompt investigation; they are not proof that the model is failing."
    return json_safe(report)
