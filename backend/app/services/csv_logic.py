"""CSV import validation and safe export helpers (pure logic)."""
from __future__ import annotations

import csv
import io
from datetime import date
from typing import Dict, List, Optional, Set

MAX_ROWS = 5000
MAX_BYTES = 5 * 1024 * 1024
CATEGORIES = {"DSA", "PYTHON", "SQL", "MACHINE_LEARNING", "APTITUDE", "COMMUNICATION", "TECHNICAL_INTERVIEW", "MOCK_INTERVIEW"}


class CsvError(ValueError):
    pass


def _s(v, max_len=200, min_len=1):
    v = (v or "").strip()
    if len(v) < min_len:
        raise ValueError("is required")
    if len(v) > max_len:
        raise ValueError(f"is longer than {max_len} characters")
    return v


def _f(lo=None, hi=None):
    def conv(v):
        try:
            x = float(str(v).strip())
        except Exception:
            raise ValueError("must be a number")
        if x != x or x in (float("inf"), float("-inf")):
            raise ValueError("must be a finite number")
        if lo is not None and x < lo:
            raise ValueError(f"must be >= {lo}")
        if hi is not None and x > hi:
            raise ValueError(f"must be <= {hi}")
        return x
    return conv


def _i(lo=None, hi=None):
    def conv(v):
        x = _f(lo, hi)(v)
        if x != int(x):
            raise ValueError("must be a whole number")
        return int(x)
    return conv


def _date(v):
    try:
        return date.fromisoformat(str(v).strip()[:10])
    except Exception:
        raise ValueError("must be an ISO date (YYYY-MM-DD)")


def _pipe(v):
    return [p.strip() for p in (v or "").split("|") if p.strip()]


def _cat(v):
    v = (v or "").strip().upper()
    if v not in CATEGORIES:
        raise ValueError(f"must be one of {sorted(CATEGORIES)}")
    return v


# kind -> required converters, optional converters, unique key columns, reference checks
SPECS: Dict[str, Dict] = {
    "students": {"required": {"student_id": lambda v: _s(v, 40, 3), "name": lambda v: _s(v, 120, 2), "department": lambda v: _s(v, 60, 2),
                              "batch": _i(2000, 2100), "semester": _i(1, 12), "cgpa": _f(0, 10)},
                 "optional": {"resume_score": _f(0, 100), "email": lambda v: _s(v, 255)}, "unique": ["student_id"]},
    "skills": {"required": {"name": lambda v: _s(v, 80), "category": lambda v: _s(v, 60)}, "optional": {}, "unique": ["name"]},
    "assessments": {"required": {"student_id": lambda v: _s(v, 40), "assessment_type": lambda v: _s(v, 40, 2), "category": _cat,
                                 "score": _f(0), "max_score": _f(0.0001), "assessment_date": _date}, "optional": {}, "unique": [],
                    "refs": {"student_id": "students"}},
    "companies": {"required": {"name": lambda v: _s(v, 160, 2), "industry": lambda v: _s(v, 100, 2), "role": lambda v: _s(v, 160, 2),
                               "minimum_cgpa": _f(0, 10)},
                  "optional": {"required_skills": _pipe, "preferred_skills": _pipe, "description": lambda v: _s(v or "-", 4000),
                               "minimum_readiness": _f(0, 100)}, "unique": ["name"]},
    "outcomes": {"required": {"student_id": lambda v: _s(v, 40), "company": lambda v: _s(v, 160), "role": lambda v: _s(v, 160),
                              "package": _f(0, 1000), "placement_date": _date}, "optional": {}, "unique": ["student_id"],
                 "refs": {"student_id": "students", "company": "companies"}},
}


def parse_csv(content: bytes) -> List[Dict[str, str]]:
    if len(content) > MAX_BYTES:
        raise CsvError(f"File is larger than {MAX_BYTES // (1024 * 1024)} MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvError("File must be UTF-8 encoded CSV")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise CsvError("The CSV has no header row")
    rows = []
    for i, row in enumerate(reader):
        if i >= MAX_ROWS:
            raise CsvError(f"More than {MAX_ROWS} rows; split the file")
        rows.append({(k or "").strip(): (v if v is not None else "") for k, v in row.items()})
    cols = [h.strip() for h in reader.fieldnames]
    for r in rows:
        r["__columns__"] = cols  # type: ignore
    return rows


def validate(kind: str, rows: List[Dict], existing: Optional[Dict[str, Set[str]]] = None) -> Dict:
    """existing: {"students": ids, "companies": names, "skills": names, "<kind>_existing": keys already in the database}."""
    if kind not in SPECS:
        raise CsvError(f"Unsupported import type '{kind}'. Supported: {sorted(SPECS)}")
    spec, existing = SPECS[kind], existing or {}
    columns = set(rows[0]["__columns__"]) if rows else set()
    missing = [c for c in spec["required"] if c not in columns]
    unknown = sorted(c for c in columns if c not in set(spec["required"]) | set(spec["optional"]))
    if missing:
        return {"kind": kind, "total_rows": len(rows), "valid_rows": [], "missing_columns": missing, "unknown_columns": unknown,
                "errors": [{"row": 0, "field": ",".join(missing), "message": "missing required column(s)"}]}
    errors: List[Dict] = []
    valid: List[Dict] = []
    seen: Dict[str, Set] = {k: set() for k in spec["unique"]}
    already: Set[str] = {a.lower() for a in existing.get(f"{kind}_existing", set())}
    for n, raw in enumerate(rows, start=2):               # row 1 is the header
        out: Dict = {}
        bad = False
        for col, conv in {**spec["required"], **spec["optional"]}.items():
            val = raw.get(col, "")
            if col in spec["optional"] and (val is None or str(val).strip() == ""):
                continue
            try:
                out[col] = conv(val)
            except ValueError as exc:
                errors.append({"row": n, "field": col, "message": str(exc)})
                bad = True
        for col in spec["unique"]:                      # duplicates are reported even when other fields of the row are invalid
            if col not in out:
                continue
            key = str(out[col]).lower()
            if key in seen[col]:
                errors.append({"row": n, "field": col, "message": f"duplicate value '{out[col]}' in file"}); bad = True
            elif key in already:
                errors.append({"row": n, "field": col, "message": f"'{out[col]}' already exists in the database"}); bad = True
            seen[col].add(key)
        if not bad and kind == "assessments" and out["score"] > out["max_score"]:
            errors.append({"row": n, "field": "score", "message": "score cannot exceed max_score"}); bad = True
        if not bad:
            for col, ref_kind in spec.get("refs", {}).items():
                if str(out[col]).lower() not in {x.lower() for x in existing.get(ref_kind, set())}:
                    errors.append({"row": n, "field": col, "message": f"references unknown {ref_kind[:-1]} '{out[col]}'"}); bad = True
        if not bad:
            valid.append(out)
    return {"kind": kind, "total_rows": len(rows), "valid_rows": valid, "errors": errors, "missing_columns": [], "unknown_columns": unknown}


def safe_cell(v):
    """Neutralise spreadsheet formula injection in exported text cells."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def to_csv(header: List[str], rows: List[List]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([safe_cell(c) for c in r])
    return buf.getvalue()
