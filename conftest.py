"""Repository-level pytest configuration: makes `ml`, `app` and `scripts` importable from any working directory,
independent of pytest's `pythonpath` ini option (older pytest versions ignore it)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for p in (ROOT, ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
