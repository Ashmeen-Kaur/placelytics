"""Dataset loading, validation, splitting and preprocessing."""
from __future__ import annotations

from typing import Tuple

import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.config import DATASET_PATH, FEATURE_COLUMNS, LEAKAGE_EXCLUDED, RANDOM_STATE, TARGET


class DatasetError(ValueError):
    """Raised when the dataset fails validation."""


def load_dataset(path=DATASET_PATH) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except FileNotFoundError as exc:
        raise DatasetError(f"Dataset not found at {path}. Run: python -m scripts.generate_synthetic_data") from exc


def validate_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Check schema, leakage columns, target values and obvious range problems."""
    missing = [c for c in FEATURE_COLUMNS + [TARGET] if c not in df.columns]
    if missing:
        raise DatasetError(f"Missing columns: {missing}")
    leaked = [c for c in LEAKAGE_EXCLUDED if c in FEATURE_COLUMNS]
    if leaked:
        raise DatasetError(f"Leakage columns present in feature list: {leaked}")
    if not set(df[TARGET].dropna().unique()).issubset({0, 1}):
        raise DatasetError("Target must be binary (0/1).")
    if df[TARGET].isna().any():
        raise DatasetError("Target contains missing values.")
    if df[TARGET].nunique() < 2:
        raise DatasetError("Target has a single class; cannot train.")
    if len(df) < 60:
        raise DatasetError("Dataset too small to train and evaluate (need >= 60 rows).")
    if not df["cgpa"].between(0, 10).all():
        raise DatasetError("cgpa must be within 0-10.")
    return df.drop_duplicates().reset_index(drop=True)


def split_features_target(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    return df[FEATURE_COLUMNS].copy(), df[TARGET].astype(int)


def train_val_test_split(X: pd.DataFrame, y: pd.Series, val_size=0.2, test_size=0.2, seed: int = RANDOM_STATE):
    """Stratified 60/20/20 split."""
    X_tmp, X_test, y_tmp, y_test = train_test_split(X, y, test_size=test_size, stratify=y, random_state=seed)
    rel_val = val_size / (1.0 - test_size)
    X_train, X_val, y_train, y_val = train_test_split(X_tmp, y_tmp, test_size=rel_val, stratify=y_tmp,
                                                      random_state=seed)
    return X_train, X_val, X_test, y_train, y_val, y_test


def make_pipeline(estimator, scale: bool) -> Pipeline:
    """Median imputation (+ standard scaling for linear models) followed by the estimator.
    Column names are preserved so explainers can map contributions back to features."""
    steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale:
        steps.append(("scaler", StandardScaler()))
    steps.append(("model", estimator))
    return Pipeline(steps)
