"""Thin backend wrapper around the reusable `ml` package (loads the trained model once)."""
import logging
from threading import Lock
from typing import Dict

from ml.explainability.explain import explain_instance
from ml.jsonsafe import json_safe
from ml.inference import ModelNotAvailable, load_bundle, load_metrics, predict_features

from app.core.config import settings

log = logging.getLogger("placelytics.ml")
_bundle: Dict | None = None
_lock = Lock()


def get_bundle(force_reload: bool = False) -> Dict:
    global _bundle
    with _lock:
        if _bundle is None or force_reload:
            _bundle = load_bundle(settings.MODEL_PATH)
            log.info("Loaded model %s", _bundle["model_version"])
        return _bundle


def is_available() -> bool:
    try:
        get_bundle()
        return True
    except ModelNotAvailable:
        return False


def predict(features: Dict) -> Dict:
    return predict_features(get_bundle(), features)


def explain(features: Dict, top_k: int | None = None) -> Dict:
    return explain_instance(get_bundle(), features, top_k=top_k)


def model_info() -> Dict:
    info = load_metrics(settings.METRICS_PATH)
    info["loaded_model_version"] = get_bundle()["model_version"] if is_available() else None
    return json_safe(info)
