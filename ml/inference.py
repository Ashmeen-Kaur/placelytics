"""Model loading and prediction used by the backend (and tests)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

import joblib
import pandas as pd

from ml.jsonsafe import json_safe
from ml.config import FEATURE_COLUMNS, METRICS_PATH, MODEL_PATH, prediction_label


class ModelNotAvailable(RuntimeError):
    pass


def load_bundle(path: Optional[Path] = None) -> Dict:
    path = Path(path or MODEL_PATH)
    if not path.exists():
        raise ModelNotAvailable(f"Model file not found at {path}. Train it with: python -m ml.training.train")
    try:
        bundle = joblib.load(path)
    except Exception as exc:          # pickles break across scikit-learn / numpy / pandas versions
        raise ModelNotAvailable(f"The model file at {path} cannot be loaded with the installed libraries "
                                f"({exc.__class__.__name__}). Retrain it with: python -m ml.training.train") from exc
    saved = bundle.get("library_versions") or {}
    if saved:
        import numpy, sklearn
        def mm(v): return ".".join(str(v).split(".")[:2])
        if mm(saved.get("scikit-learn", sklearn.__version__)) != mm(sklearn.__version__) or \
                str(saved.get("numpy", numpy.__version__)).split(".")[0] != numpy.__version__.split(".")[0]:
            raise ModelNotAvailable(f"The model was trained with scikit-learn {saved.get('scikit-learn')} / numpy {saved.get('numpy')} but "
                                    f"{sklearn.__version__} / {numpy.__version__} are installed. Retrain it with: python -m ml.training.train")
    return bundle


def load_metrics(path: Optional[Path] = None) -> Dict:
    path = Path(path or METRICS_PATH)
    if not path.exists():
        raise ModelNotAvailable(f"Metrics file not found at {path}. Train the model first.")
    return json_safe(json.loads(path.read_text(encoding="utf-8")))


def predict_features(bundle: Dict, features: Dict) -> Dict:
    x = pd.DataFrame([{c: features.get(c) for c in FEATURE_COLUMNS}], columns=FEATURE_COLUMNS).astype(float)
    p = float(bundle["pipeline"].predict_proba(x)[0, 1])
    return {"probability": p, "label": prediction_label(p), "model_version": bundle["model_version"],
            "model_name": bundle["model_name"]}
