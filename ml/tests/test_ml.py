import joblib
import numpy as np
import pandas as pd
import pytest

from ml.config import FEATURE_COLUMNS, LEAKAGE_EXCLUDED, TARGET
from ml.evaluation.metrics import evaluate
from ml.explainability.explain import explain_instance
from ml.features import compute_features, profile_completeness
from ml.inference import ModelNotAvailable, load_bundle, predict_features
from ml.preprocessing.pipeline import (DatasetError, load_dataset, make_pipeline, split_features_target,
                                       train_val_test_split, validate_dataset)
from ml.readiness import WEIGHTS, compute_readiness


@pytest.fixture(scope="module")
def dataset(dataset_file):
    return validate_dataset(load_dataset())


def test_dataset_loading_and_schema(dataset):
    assert len(dataset) >= 300
    assert set(FEATURE_COLUMNS + [TARGET]).issubset(dataset.columns)
    assert set(dataset[TARGET].unique()) == {0, 1}


def test_no_leakage_columns_in_features():
    assert not set(LEAKAGE_EXCLUDED) & set(FEATURE_COLUMNS)


def test_validation_rejects_bad_data(dataset):
    with pytest.raises(DatasetError):
        validate_dataset(dataset.drop(columns=["cgpa"]))
    bad = dataset.copy()
    bad[TARGET] = 1
    with pytest.raises(DatasetError):
        validate_dataset(bad)


def test_split_is_stratified_and_disjoint(dataset):
    X, y = split_features_target(dataset)
    Xtr, Xva, Xte, ytr, yva, yte = train_val_test_split(X, y)
    assert len(Xtr) + len(Xva) + len(Xte) == len(X)
    assert not set(Xtr.index) & set(Xte.index)
    assert abs(ytr.mean() - yte.mean()) < 0.1


def test_preprocessing_handles_missing_values(dataset):
    from sklearn.linear_model import LogisticRegression
    X, y = split_features_target(dataset)
    X = X.copy()
    X.iloc[0, 1] = np.nan
    pipe = make_pipeline(LogisticRegression(max_iter=1000), scale=True).fit(X, y)
    assert np.isfinite(pipe.predict_proba(X)[:, 1]).all()


def test_training_and_evaluation_beat_chance(dataset):
    from sklearn.ensemble import RandomForestClassifier
    X, y = split_features_target(dataset)
    Xtr, Xva, Xte, ytr, yva, yte = train_val_test_split(X, y)
    pipe = make_pipeline(RandomForestClassifier(n_estimators=100, random_state=1), scale=False).fit(Xtr, ytr)
    m = evaluate(pipe, Xte, yte)
    assert m["roc_auc"] > 0.65
    assert sum(m["confusion_matrix"].values()) == len(yte)


def test_saved_model_predicts_valid_probability(bundle, dataset):
    row = dataset.iloc[0].to_dict()
    out = predict_features(bundle, row)
    assert 0.0 <= out["probability"] <= 1.0
    assert out["label"] in {"High likelihood", "Medium likelihood", "Low likelihood"}
    assert out["model_version"] == bundle["model_version"]


def test_explanation_structure(bundle, dataset):
    row = dataset.iloc[3].to_dict()
    e = explain_instance(bundle, row)
    assert len(e["contributions"]) == len(FEATURE_COLUMNS)
    assert e["method"] in {"shap_tree", "shap_linear", "occlusion_fallback"}
    assert e["is_shap"] == e["method"].startswith("shap")
    mags = [abs(c["contribution"]) for c in e["contributions"]]
    assert mags == sorted(mags, reverse=True)


def test_feature_engineering_and_readiness():
    from datetime import date
    profile = {
        "cgpa": 8.0, "resume_score": 70,
        "assessments": [{"category": "PYTHON", "score": 40, "max_score": 50, "date": date(2026, 1, 1)},
                        {"category": "PYTHON", "score": 45, "max_score": 50, "date": date(2026, 3, 1)}],
        "projects": [{"quality_score": 80}], "certification_count": 2,
        "skills": [{"name": "Python", "proficiency": 80}, {"name": "SQL", "proficiency": 20}],
    }
    f = compute_features(profile)
    assert f["python_score"] == pytest.approx(85.0)
    assert f["dsa_score"] is None
    assert f["skill_count"] == 1
    assert f["improvement_rate"] == pytest.approx(10.0)
    assert 0 < profile_completeness(profile) < 100
    r = compute_readiness(f)
    assert 0 <= r["score"] <= 100
    assert sum(d["contribution"] for d in r["dimensions"]) == pytest.approx(r["score"], abs=0.1)
    assert sum(WEIGHTS.values()) == 100


def test_readiness_is_monotonic_in_evidence():
    weak = {k: 30.0 for k in FEATURE_COLUMNS}
    strong = {k: 90.0 for k in FEATURE_COLUMNS}
    weak["cgpa"], strong["cgpa"] = 6.0, 9.0
    assert compute_readiness(strong)["score"] > compute_readiness(weak)["score"]


def test_incompatible_or_missing_model_gives_clear_error(tmp_path):
    with pytest.raises(ModelNotAvailable) as missing:
        load_bundle(tmp_path / "nope.joblib")
    assert "Train it with" in str(missing.value)
    bad = tmp_path / "bad.joblib"
    bad.write_bytes(b"corrupt")
    with pytest.raises(ModelNotAvailable) as corrupt:
        load_bundle(bad)
    assert "Retrain" in str(corrupt.value)


def test_model_trained_with_other_library_versions_is_rejected(candidate, tmp_path):
    bundle = joblib.load(candidate["artifact_path"])
    bundle["library_versions"] = {"scikit-learn": "0.20.0", "numpy": "1.0.0"}
    path = tmp_path / "old.joblib"
    joblib.dump(bundle, path)
    with pytest.raises(ModelNotAvailable) as exc:
        load_bundle(path)
    assert "Retrain" in str(exc.value)
