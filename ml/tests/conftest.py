"""ML test fixtures. The tests build their OWN dataset (if missing) and model in a temp folder, so they never depend on a
pre-built binary model file (which can be incompatible with the scikit-learn / numpy versions installed on your machine)."""
import joblib
import pytest

from ml.config import DATASET_PATH, FEATURE_COLUMNS, ID_COLUMN, TARGET


@pytest.fixture(scope="session", autouse=True)
def dataset_file():
    if not DATASET_PATH.exists():
        from scripts.generate_synthetic_data import generate
        _, ds = generate(42)
        DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
        ds[[ID_COLUMN, "department"] + FEATURE_COLUMNS + [TARGET]].to_csv(DATASET_PATH, index=False)
    return DATASET_PATH


@pytest.fixture(scope="session")
def candidate(tmp_path_factory, dataset_file):
    """One real training run (all candidate models) shared by the whole test session."""
    from ml.training.train import train_candidate
    return train_candidate(out_root=tmp_path_factory.mktemp("versions"))


@pytest.fixture(scope="session")
def bundle(candidate):
    return joblib.load(candidate["artifact_path"])
