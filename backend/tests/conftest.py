"""Backend test configuration: isolated SQLite database, optional web stack.

The pure-logic tests (test_logic.py) need only numpy/pandas/scikit-learn. The API tests need the web stack; when it is not
installed they are skipped with a message instead of breaking the whole test session (including the ML tests).
"""
import os
import sys
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="placelytics_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["JWT_SECRET"] = "test-secret-not-for-production"
os.environ["RESUME_DIR"] = str(_tmp / "resumes")
os.environ["LLM_PROVIDER"] = "none"

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

try:
    import fastapi, httpx, sqlalchemy, pydantic_settings, jwt, bcrypt  # noqa: E401,F401
    WEB_STACK = True
except ImportError as _exc:
    WEB_STACK = False
    collect_ignore = ["test_api.py", "test_phase2_api.py", "web_fixtures.py"]
    print(f"\n[tests] web dependencies missing ({_exc}); API tests skipped. Install with: pip install -r backend/requirements.txt")

if WEB_STACK:
    from tests.web_fixtures import PW, auth, client, db, trained_model  # noqa: F401
else:
    PW = "unused"

    def auth(*args, **kwargs):
        raise RuntimeError("web dependencies not installed")
