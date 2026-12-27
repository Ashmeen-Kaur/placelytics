"""Make arbitrary metric / parameter structures strictly JSON-safe.

Why: `json.dumps` happily writes NaN/Infinity (e.g. XGBoost's default parameter `missing=nan`), but FastAPI's JSON responses and
PostgreSQL JSON columns reject them, which surfaced as "Internal server error" on the Admin > Model information card.
"""
from __future__ import annotations

import math
from typing import Any


def json_safe(obj: Any) -> Any:
    """Recursively convert numpy scalars/arrays to Python types and non-finite floats to None."""
    try:
        import numpy as np
    except ImportError:  # pragma: no cover
        np = None
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [json_safe(v) for v in obj]
    if np is not None:
        if isinstance(obj, np.generic):
            obj = obj.item()
        elif isinstance(obj, np.ndarray):
            return json_safe(obj.tolist())
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    return str(obj)
