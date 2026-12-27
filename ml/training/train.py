"""Train, compare and persist placement-outcome models (reproducible, versioned, leakage-checked).

CLI (repo root):  python -m ml.training.train   -> trains and promotes the validated result to the active model
Library use:      train_candidate(...)          -> writes ONLY a versioned candidate artifact (never touches the active model);
                                                   activation is a separate, validated step.
"""
from __future__ import annotations

import hashlib
import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score

from ml.config import (DATASET_PATH, FEATURE_COLUMNS, FEATURE_LABELS, LEAKAGE_EXCLUDED, METRICS_PATH, MODEL_DIR,
                       MODEL_PATH, RANDOM_STATE, TARGET)
from ml.evaluation.metrics import evaluate
from ml.jsonsafe import json_safe
from ml.preprocessing.pipeline import (load_dataset, make_pipeline, split_features_target, train_val_test_split,
                                       validate_dataset)

log = logging.getLogger("placelytics.ml.train")
VERSIONS_DIR = MODEL_DIR / "versions"

try:
    from xgboost import XGBClassifier
    XGB_AVAILABLE = True
except Exception:  # xgboost is optional
    XGBClassifier = None
    XGB_AVAILABLE = False


_XGB_OK = None


def xgboost_usable() -> bool:
    """XGBoost is optional AND must actually work with the installed scikit-learn (some version pairs are incompatible)."""
    global _XGB_OK
    if _XGB_OK is None:
        _XGB_OK = False
        if XGB_AVAILABLE:
            try:
                rng = np.random.default_rng(0)
                import pandas as pd
                X = pd.DataFrame(rng.normal(size=(40, 3)), columns=list("abc"))
                y = np.array([0, 1] * 20)
                probe = make_pipeline(XGBClassifier(n_estimators=5, max_depth=2, eval_metric="logloss", n_jobs=1), scale=False)
                cross_val_score(probe, X, y, cv=2, scoring="roc_auc")
                probe.fit(X, y).predict_proba(X)
                _XGB_OK = True
            except Exception as exc:       # pragma: no cover - depends on installed versions
                log.warning("XGBoost is installed but not usable with this scikit-learn (%s); skipping it.", exc)
    return _XGB_OK


def candidate_models(seed: int = RANDOM_STATE):
    models = {
        "logistic_regression": make_pipeline(LogisticRegression(max_iter=2000, C=0.5, random_state=seed), scale=True),
        "random_forest": make_pipeline(RandomForestClassifier(n_estimators=300, max_depth=6, min_samples_leaf=3,
                                                              random_state=seed, n_jobs=-1), scale=False),
    }
    if xgboost_usable():
        models["xgboost"] = make_pipeline(XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8,
                                                        colsample_bytree=0.8, eval_metric="logloss", random_state=seed,
                                                        n_jobs=1), scale=False)
    return models


def library_versions() -> Dict[str, str]:
    import pandas, sklearn
    return {"scikit-learn": sklearn.__version__, "numpy": np.__version__, "pandas": pandas.__version__}


def file_fingerprint(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def _jsonable_params(est) -> Dict:
    return {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)) for k, v in est.get_params().items()}


def train_candidate(dataset_path: Path = DATASET_PATH, out_root: Optional[Path] = None, seed: int = RANDOM_STATE) -> Dict:
    """Train all candidates, select by validation ROC-AUC, write artifact + metrics under versions/<version>/."""
    df = validate_dataset(load_dataset(dataset_path))
    X, y = split_features_target(df)
    X_train, X_val, X_test, y_train, y_val, y_test = train_val_test_split(X, y, seed=seed)
    results, fitted = {}, {}
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    tv_idx = X_train.index.union(X_val.index)
    X_tv, y_tv = X.loc[tv_idx], y.loc[tv_idx]

    baseline = make_pipeline(DummyClassifier(strategy="prior"), scale=False).fit(X_train, y_train)
    baseline_metrics = {"validation": evaluate(baseline, X_val, y_val), "test": evaluate(baseline, X_test, y_test),
                        "description": "Always predicts the majority class (ROC-AUC 0.5 by construction)"}

    skipped: Dict[str, str] = {}
    for name, pipe in candidate_models(seed).items():
        try:
            pipe.fit(X_train, y_train)
            cv_scores = cross_val_score(pipe, X_tv, y_tv, cv=cv, scoring="roc_auc")
            results[name] = {"validation": evaluate(pipe, X_val, y_val), "test": evaluate(pipe, X_test, y_test),
                             "cv_roc_auc_mean": float(np.mean(cv_scores)), "cv_roc_auc_std": float(np.std(cv_scores)),
                             "params": _jsonable_params(pipe[-1])}
            fitted[name] = pipe
        except Exception as exc:           # one failing candidate must not stop the others
            skipped[name] = f"{exc.__class__.__name__}: {exc}"[:300]
            log.warning("Candidate %s failed and was skipped: %s", name, skipped[name])
    if not results:
        raise RuntimeError(f"No candidate model could be trained: {skipped}")
    # Selection uses validation only (tie-break validation F1). The test split is never used to choose or tune.
    selected = max(results, key=lambda n: (round(results[n]["validation"]["roc_auc"], 4), results[n]["validation"]["f1"]))
    pipe = fitted[selected]
    perm = permutation_importance(pipe, X_val, y_val, scoring="roc_auc", n_repeats=20, random_state=seed)
    importance = sorted(
        [{"feature": c, "label": FEATURE_LABELS[c], "importance": float(m), "std": float(s)}
         for c, m, s in zip(FEATURE_COLUMNS, perm.importances_mean, perm.importances_std)],
        key=lambda d: d["importance"], reverse=True)

    now = datetime.now(timezone.utc)
    version = f"{selected}-{now.strftime('%Y%m%d%H%M%S')}"
    bg = X_train.sample(n=min(100, len(X_train)), random_state=seed)
    bundle = {
        "pipeline": pipe, "model_name": selected, "model_version": version, "feature_names": FEATURE_COLUMNS,
        "feature_medians": X_train.median().to_dict(), "background": bg,
        "background_transformed": pipe[:-1].transform(bg), "background_probabilities": pipe.predict_proba(bg)[:, 1],
        "reference_features": X_train.reset_index(drop=True),   # used by drift monitoring
        "library_versions": library_versions(),
    }
    out_dir = Path(out_root or VERSIONS_DIR) / version
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = out_dir / "model.joblib"
    joblib.dump(bundle, artifact)
    try:
        import shap  # noqa: F401
        explain_method = "SHAP (TreeExplainer / LinearExplainer)"
    except Exception:
        explain_method = "occlusion fallback (shap not installed)"

    def dist(s):
        return {"n": int(len(s)), "positives": int(s.sum()), "positive_rate": float(s.mean())}

    metrics = {
        "model_version": version, "selected_model": selected, "trained_at": now.isoformat(), "random_state": seed,
        "selection_criterion": "highest validation ROC-AUC (tie-break: validation F1); test split reported only",
        "baseline": baseline_metrics, "models": results,
        "feature_importance_permutation_validation": importance,
        "dataset": {"path": Path(dataset_path).name, "fingerprint": file_fingerprint(dataset_path), "rows": int(len(df)),
                    "train": int(len(X_train)), "validation": int(len(X_val)), "test": int(len(X_test)),
                    "placement_rate": float(y.mean()), "features": FEATURE_COLUMNS, "target": TARGET,
                    "class_distribution": {"train": dist(y_train), "validation": dist(y_val), "test": dist(y_test)},
                    "label": "SYNTHETIC DEMO DATA - metrics demonstrate the pipeline, not real-world accuracy"},
        "leakage_excluded_columns": LEAKAGE_EXCLUDED, "explainability": explain_method, "xgboost_evaluated": "xgboost" in results,
        "skipped_models": skipped, "library_versions": library_versions(),
    }
    metrics = json_safe(metrics)                      # strict JSON: no NaN / Infinity / numpy types
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding="utf-8")
    return {"version": version, "algorithm": selected, "artifact_path": str(artifact), "metrics_path": str(out_dir / "metrics.json"),
            "metrics": metrics, "params": results[selected]["params"], "features": FEATURE_COLUMNS,
            "dataset_fingerprint": metrics["dataset"]["fingerprint"]}


def validate_artifact(artifact_path: str, metrics: Dict, min_auc: float = 0.6, dataset_path: Path = DATASET_PATH):
    """Gate before activation. Returns (ok, problems)."""
    problems = []
    p = Path(artifact_path)
    if not p.exists():
        return False, [f"artifact not found: {p}"]
    try:
        bundle = joblib.load(p)
    except Exception as exc:
        return False, [f"artifact cannot be loaded: {exc}"]
    for key in ("pipeline", "model_version", "model_name", "feature_names", "feature_medians", "background_probabilities"):
        if key not in bundle:
            problems.append(f"artifact missing key '{key}'")
    if bundle.get("feature_names") != FEATURE_COLUMNS:
        problems.append("artifact feature list differs from the application feature list")
    try:
        auc = metrics["models"][metrics["selected_model"]]["test"]["roc_auc"]
        if not np.isfinite(auc) or auc < min_auc:
            problems.append(f"test ROC-AUC {auc:.3f} is below the activation minimum {min_auc}")
    except Exception:
        problems.append("metrics are missing or malformed")
    if not problems:
        try:
            import pandas as pd
            sample = (pd.read_csv(dataset_path)[FEATURE_COLUMNS].head(5) if Path(dataset_path).exists()
                      else pd.DataFrame([bundle["feature_medians"]])[FEATURE_COLUMNS])
            proba = bundle["pipeline"].predict_proba(sample)[:, 1]
            if not np.isfinite(proba).all() or ((proba < 0) | (proba > 1)).any():
                problems.append("artifact produced invalid probabilities")
        except Exception as exc:
            problems.append(f"artifact failed a test prediction: {exc}")
    return (not problems), problems


def promote_to_active(artifact_path: str, metrics_path: str, model_path: Path = MODEL_PATH, metrics_target: Path = METRICS_PATH):
    """Atomically copy a validated artifact to the active location (previous versions stay in versions/)."""
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_m, tmp_j = model_path.with_suffix(".tmp"), Path(str(metrics_target) + ".tmp")
    shutil.copyfile(artifact_path, tmp_m)
    shutil.copyfile(metrics_path, tmp_j)
    tmp_m.replace(model_path)
    tmp_j.replace(metrics_target)


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    res = train_candidate()
    m = res["metrics"]
    log.info("Rows: train=%d val=%d test=%d | placement rate=%.3f", m["dataset"]["train"], m["dataset"]["validation"],
             m["dataset"]["test"], m["dataset"]["placement_rate"])
    for name, r in m["models"].items():
        log.info("%-20s val AUC=%.3f F1=%.3f | test AUC=%.3f acc=%.3f", name, r["validation"]["roc_auc"], r["validation"]["f1"],
                 r["test"]["roc_auc"], r["test"]["accuracy"])
    log.info("Baseline (majority class) test accuracy=%.3f", m["baseline"]["test"]["accuracy"])
    ok, problems = validate_artifact(res["artifact_path"], m)
    if not ok:
        raise SystemExit("Candidate failed validation, active model NOT replaced: " + "; ".join(problems))
    promote_to_active(res["artifact_path"], res["metrics_path"])
    log.info("Selected %s -> active model %s", res["algorithm"], MODEL_PATH)


if __name__ == "__main__":
    main()
