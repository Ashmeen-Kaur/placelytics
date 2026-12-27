"""Helper scripts. Importing this package makes `ml` and `app` importable when
scripts are run from the repository root with `python -m scripts.<name>`."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
