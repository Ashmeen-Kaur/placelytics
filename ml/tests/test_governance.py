import json
import shutil

import joblib
import numpy as np
import pandas as pd
import pytest

from ml import monitoring
from ml.config import DATASET_PATH, FEATURE_COLUMNS
from ml.preprocessing.pipeline import DatasetError
from ml.training import train as T


def test_candidate_written_only_to_versions_dir_and_reports_baseline(candidate):
    m = candidate["metrics"]
    assert candidate["artifact_path"].endswith("model.joblib") and "baseline" in m
    assert m["baseline"]["test"]["roc_auc"] == pytest.approx(0.5)
    assert m["dataset"]["class_distribution"]["test"]["n"] == m["dataset"]["test"]
    assert m["models"][m["selected_model"]]["test"]["roc_auc"] > m["baseline"]["test"]["roc_auc"]
    assert candidate["dataset_fingerprint"]


def test_valid_candidate_passes_validation(candidate):
    ok, problems = T.validate_artifact(candidate["artifact_path"], candidate["metrics"])
    assert ok, problems


def test_invalid_artifacts_are_rejected(candidate, tmp_path):
    ok, problems = T.validate_artifact(str(tmp_path / "missing.joblib"), candidate["metrics"])
    assert not ok and "not found" in problems[0]
    corrupt = tmp_path / "bad.joblib"
    corrupt.write_bytes(b"not a model")
    assert not T.validate_artifact(str(corrupt), candidate["metrics"])[0]
    weak = json.loads(json.dumps(candidate["metrics"]))
    weak["models"][weak["selected_model"]]["test"]["roc_auc"] = 0.51
    ok, problems = T.validate_artifact(candidate["artifact_path"], weak)
    assert not ok and any("ROC-AUC" in p for p in problems)
    bundle = joblib.load(candidate["artifact_path"])
    bundle["feature_names"] = FEATURE_COLUMNS[:-1]
    wrong = tmp_path / "wrong.joblib"
    joblib.dump(bundle, wrong)
    assert not T.validate_artifact(str(wrong), candidate["metrics"])[0]


def test_failed_training_does_not_touch_active_model(tmp_path):
    bad = tmp_path / "bad.csv"
    pd.DataFrame({"cgpa": [7.0] * 10}).to_csv(bad, index=False)
    active = tmp_path / "active.joblib"
    active.write_bytes(b"ORIGINAL")
    with pytest.raises(DatasetError):
        T.train_candidate(dataset_path=bad, out_root=tmp_path / "v")
    assert active.read_bytes() == b"ORIGINAL"


def test_promote_and_rollback_roundtrip(candidate, tmp_path):
    active, metrics = tmp_path / "active.joblib", tmp_path / "metrics.json"
    T.promote_to_active(candidate["artifact_path"], candidate["metrics_path"], active, metrics)
    assert joblib.load(active)["model_version"] == candidate["version"]
    second = tmp_path / "second.joblib"
    shutil.copyfile(candidate["artifact_path"], second)
    T.promote_to_active(str(second), candidate["metrics_path"], active, metrics)   # switching versions (rollback) is the same atomic copy
    assert active.exists() and not list(tmp_path.glob("*.tmp"))


def test_monitoring_psi_and_input_quality():
    rng = np.random.default_rng(0)
    ref = pd.DataFrame({c: rng.normal(60, 10, 300) for c in FEATURE_COLUMNS})
    same = pd.DataFrame({c: rng.normal(60, 10, 200) for c in FEATURE_COLUMNS})
    shifted = same.copy()
    shifted["dsa_score"] = shifted["dsa_score"] + 25
    assert monitoring.feature_drift(ref, same)["status"] in ("stable", "moderate")
    drift = monitoring.feature_drift(ref, shifted)
    assert drift["status"] == "significant" and drift["features"][0]["feature"] == "dsa_score"
    assert monitoring.feature_drift(ref, same.head(5))["status"] == "insufficient_data"
    bad = same.copy()
    bad.loc[0, "cgpa"] = 14
    bad.loc[1, "sql_score"] = np.nan
    q = monitoring.input_quality(bad)
    assert q["status"] == "attention" and {i["feature"] for i in q["issues"]} >= {"cgpa", "sql_score"}
    assert monitoring.ground_truth_performance([1, 0, 1], [0.9, 0.2, 0.7])["status"] == "insufficient_data"
    p = monitoring.prediction_drift(rng.uniform(0, 1, 300), rng.uniform(0.5, 1, 100))
    assert p["status"] in ("moderate", "significant")


def test_one_failing_candidate_is_skipped_not_fatal(tmp_path):
    """A candidate that breaks (e.g. an incompatible optional library) must not stop training of the others."""
    from sklearn.base import BaseEstimator, ClassifierMixin
    from ml.preprocessing.pipeline import make_pipeline

    class Broken(ClassifierMixin, BaseEstimator):
        def fit(self, X, y):
            raise RuntimeError("simulated incompatible library")

    original = T.candidate_models

    def with_broken(seed=42):
        models = original(seed)
        models["broken_model"] = make_pipeline(Broken(), scale=False)
        return models

    T.candidate_models = with_broken
    try:
        res = T.train_candidate(out_root=tmp_path / "v")
    finally:
        T.candidate_models = original
    assert "broken_model" in res["metrics"]["skipped_models"]
    assert res["algorithm"] != "broken_model" and "broken_model" not in res["metrics"]["models"]
    assert "scikit-learn" in res["metrics"]["library_versions"]


from sklearn.linear_model import LogisticRegression  # noqa: E402


class WithNaNParam(LogisticRegression):
    """Mimics XGBoost's default `missing=nan` constructor parameter; heavily regularised so it is never selected."""

    def __init__(self, missing=float("nan"), C=1e-6):
        super().__init__(C=C, max_iter=500)
        self.missing = missing


def test_metrics_with_nan_parameters_are_strict_json(tmp_path):
    """Regression: XGBoost's default `missing=nan` was written into metrics.json, which FastAPI cannot serialise
    (Admin > Model information showed 'Internal server error')."""
    from ml.preprocessing.pipeline import make_pipeline

    original = T.candidate_models

    def patched(seed=42):
        models = original(seed)
        models["nan_param_model"] = make_pipeline(WithNaNParam(), scale=True)
        return models

    T.candidate_models = patched
    try:
        res = T.train_candidate(out_root=tmp_path / "v")
    finally:
        T.candidate_models = original
    assert "nan_param_model" in res["metrics"]["models"]
    text = open(res["metrics_path"], encoding="utf-8").read()
    json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-strict JSON constant {c}")))
    json.dumps(res["metrics"], allow_nan=False)           # what FastAPI / PostgreSQL JSON require
    assert res["metrics"]["models"]["nan_param_model"]["params"]["missing"] is None


def test_legacy_metrics_file_with_nan_is_sanitised_on_load(tmp_path):
    from ml.inference import load_metrics
    legacy = tmp_path / "metrics.json"
    legacy.write_text('{"models": {"xgboost": {"params": {"missing": NaN, "gamma": Infinity}}}, "ok": 1}', encoding="utf-8")
    loaded = load_metrics(legacy)
    assert loaded["models"]["xgboost"]["params"] == {"missing": None, "gamma": None} and loaded["ok"] == 1
    json.dumps(loaded, allow_nan=False)


def test_json_safe_handles_numpy_and_nested_values():
    from ml.jsonsafe import json_safe
    out = json_safe({"a": np.float64("nan"), "b": [np.int64(3), float("inf")], "c": (np.float32(1.5),), "d": np.array([1.0, np.nan])})
    assert out == {"a": None, "b": [3, None], "c": [1.5], "d": [1.0, None]}
