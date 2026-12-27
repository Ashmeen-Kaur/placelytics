"""Practical model-monitoring checks. All thresholds are documented defaults, not proof of failure.

* Input quality: missing / out-of-range feature values (hard facts about the data).
* Feature drift: Population Stability Index (PSI) and two-sample KS test vs the training reference.
      PSI < 0.10 stable | 0.10-0.25 moderate shift | > 0.25 significant shift   (common industry rule of thumb)
      KS p-value < 0.01 is flagged only as "distribution differs" (with many rows tiny shifts become significant).
* Prediction drift: PSI of predicted probabilities vs the training-time probabilities.
* Ground-truth performance: ROC-AUC / accuracy on rows where the real outcome is later known.
A drifting distribution is a prompt to investigate (new cohort? new assessment scale?), NOT proof the model is wrong.
"""
from __future__ import annotations

from typing import Dict, Iterable, List

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from ml.config import FEATURE_COLUMNS

PSI_MODERATE = 0.10
PSI_SIGNIFICANT = 0.25
KS_ALPHA = 0.01
MIN_ROWS = 30   # below this, drift statistics are too noisy to report

RANGES = {c: (0.0, 100.0) for c in FEATURE_COLUMNS}
RANGES.update({"cgpa": (0.0, 10.0), "certification_count": (0.0, 50.0), "skill_count": (0.0, 60.0),
               "improvement_rate": (-100.0, 100.0)})


def psi(expected: Iterable[float], actual: Iterable[float], bins: int = 10) -> float:
    e = np.asarray(list(expected), dtype=float)
    a = np.asarray(list(actual), dtype=float)
    e, a = e[np.isfinite(e)], a[np.isfinite(a)]
    if len(e) == 0 or len(a) == 0:
        return float("nan")
    edges = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    pe = np.histogram(e, edges)[0] / len(e)
    pa = np.histogram(a, edges)[0] / len(a)
    pe, pa = np.clip(pe, 1e-4, None), np.clip(pa, 1e-4, None)
    return float(np.sum((pa - pe) * np.log(pa / pe)))


def status_for_psi(value: float) -> str:
    if not np.isfinite(value):
        return "unknown"
    return "significant" if value > PSI_SIGNIFICANT else ("moderate" if value > PSI_MODERATE else "stable")


def input_quality(df: pd.DataFrame) -> Dict:
    issues: List[Dict] = []
    for c in FEATURE_COLUMNS:
        if c not in df.columns:
            issues.append({"feature": c, "issue": "column missing", "count": len(df)})
            continue
        col = pd.to_numeric(df[c], errors="coerce")
        n_missing = int(col.isna().sum())
        lo, hi = RANGES[c]
        n_out = int(((col < lo) | (col > hi)).sum())
        if n_missing:
            issues.append({"feature": c, "issue": "missing values", "count": n_missing})
        if n_out:
            issues.append({"feature": c, "issue": f"outside expected range [{lo}, {hi}]", "count": n_out})
    return {"rows": int(len(df)), "issues": issues, "status": "ok" if not issues else "attention"}


def feature_drift(reference: pd.DataFrame, current: pd.DataFrame) -> Dict:
    if len(current) < MIN_ROWS:
        return {"status": "insufficient_data", "message": f"Need at least {MIN_ROWS} current rows (have {len(current)}).", "features": []}
    rows = []
    for c in FEATURE_COLUMNS:
        r, a = pd.to_numeric(reference[c], errors="coerce").dropna(), pd.to_numeric(current[c], errors="coerce").dropna()
        if len(r) < 5 or len(a) < 5:
            continue
        p = psi(r, a)
        ks = ks_2samp(r, a)
        rows.append({"feature": c, "psi": round(p, 4), "psi_status": status_for_psi(p), "ks_statistic": round(float(ks.statistic), 4),
                     "ks_p_value": float(ks.pvalue), "ks_flag": bool(ks.pvalue < KS_ALPHA),
                     "reference_mean": round(float(r.mean()), 3), "current_mean": round(float(a.mean()), 3)})
    rows.sort(key=lambda d: d["psi"], reverse=True)
    worst = rows[0]["psi_status"] if rows else "unknown"
    return {"status": worst, "features": rows, "note": "Shifts indicate the population changed; they do not prove the model is wrong."}


def prediction_drift(reference_probs: Iterable[float], current_probs: Iterable[float]) -> Dict:
    ref = list(reference_probs)
    cur = np.asarray(list(current_probs), dtype=float)
    if len(cur) < MIN_ROWS:
        return {"status": "insufficient_data", "message": f"Need at least {MIN_ROWS} current predictions (have {len(cur)}).", "psi": None}
    p = psi(ref, cur)
    return {"status": status_for_psi(p), "psi": round(p, 4), "reference_mean": round(float(np.mean(ref)), 4),
            "current_mean": round(float(cur.mean()), 4)}


def ground_truth_performance(y_true: Iterable[int], proba: Iterable[float]) -> Dict:
    from sklearn.metrics import accuracy_score, roc_auc_score
    y = np.asarray(list(y_true))
    p = np.asarray(list(proba), dtype=float)
    if len(y) < MIN_ROWS or len(set(y.tolist())) < 2:
        return {"status": "insufficient_data", "n": int(len(y)), "message": "Not enough labelled outcomes (need >= 30 with both classes)."}
    return {"status": "ok", "n": int(len(y)), "roc_auc": round(float(roc_auc_score(y, p)), 4),
            "accuracy": round(float(accuracy_score(y, (p >= 0.5).astype(int))), 4)}
