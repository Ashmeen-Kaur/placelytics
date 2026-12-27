"""Per-student explanations.

Primary method: real SHAP values (TreeExplainer for Random Forest / XGBoost,
LinearExplainer for Logistic Regression).

Fallback (when `shap` is not installed or fails): single-feature *occlusion* -
the change in predicted probability when one feature is replaced by its
training-set median. This is NOT SHAP and is labelled "occlusion_fallback".
"""
from __future__ import annotations

import logging
from typing import Dict, List

import numpy as np
import pandas as pd

from ml.config import FEATURE_COLUMNS, FEATURE_LABELS

log = logging.getLogger("placelytics.ml.explain")

try:  # pragma: no cover - depends on environment
    import shap  # type: ignore
    SHAP_AVAILABLE = True
except Exception:  # pragma: no cover
    shap = None
    SHAP_AVAILABLE = False


def _positive_class_values(values) -> np.ndarray:
    """Normalise SHAP output of different versions to shape (n_samples, n_features) for class 1."""
    if isinstance(values, list):
        values = values[1] if len(values) > 1 else values[0]
    values = np.asarray(values)
    if values.ndim == 3:
        values = values[:, :, 1]
    return values


def _shap_explain(bundle: Dict, x_t: np.ndarray):
    model = bundle["pipeline"][-1]
    bg = bundle["background_transformed"]
    name = bundle["model_name"]
    if name in ("random_forest", "xgboost"):
        explainer = shap.TreeExplainer(model)
        raw = explainer.shap_values(x_t)
        vals = _positive_class_values(raw)[0]
        base = explainer.expected_value
        base = float(np.ravel(base)[-1])
        unit = "probability" if name == "random_forest" else "log-odds"
        return vals, base, "shap_tree", unit
    explainer = shap.LinearExplainer(model, bg)
    vals = _positive_class_values(explainer.shap_values(x_t))[0]
    return vals, float(np.ravel(explainer.expected_value)[0]), "shap_linear", "log-odds"


def _occlusion_explain(bundle: Dict, x_df: pd.DataFrame):
    pipe = bundle["pipeline"]
    medians = bundle["feature_medians"]
    p0 = float(pipe.predict_proba(x_df)[0, 1])
    contribs = []
    for col in FEATURE_COLUMNS:
        alt = x_df.copy()
        alt[col] = medians[col]
        contribs.append(p0 - float(pipe.predict_proba(alt)[0, 1]))
    base = float(np.mean(bundle["background_probabilities"]))
    return np.array(contribs), base, "occlusion_fallback", "probability"


def explain_instance(bundle: Dict, features: Dict, top_k: int | None = None) -> Dict:
    x_df = pd.DataFrame([{c: features.get(c) for c in FEATURE_COLUMNS}], columns=FEATURE_COLUMNS).astype(float)
    pipe = bundle["pipeline"]
    method = None
    if SHAP_AVAILABLE:
        try:
            x_t = pipe[:-1].transform(x_df)
            vals, base, method, unit = _shap_explain(bundle, x_t)
        except Exception as exc:  # pragma: no cover
            log.warning("SHAP failed (%s); using occlusion fallback", exc)
            method = None
    if method is None:
        vals, base, method, unit = _occlusion_explain(bundle, x_df)

    items: List[Dict] = []
    for col, v in zip(FEATURE_COLUMNS, vals):
        raw = features.get(col)
        items.append({
            "feature": col, "label": FEATURE_LABELS[col],
            "value": None if raw is None or (isinstance(raw, float) and np.isnan(raw)) else float(raw),
            "contribution": float(v),
            "direction": "positive" if v > 0 else ("negative" if v < 0 else "neutral"),
        })
    items.sort(key=lambda d: abs(d["contribution"]), reverse=True)
    if top_k:
        items = items[:top_k]
    return {
        "method": method, "is_shap": method.startswith("shap"), "unit": unit, "base_value": float(base),
        "note": None if method.startswith("shap") else
        "SHAP is not available in this environment; showing occlusion-based feature impact (not SHAP).",
        "contributions": items,
    }
