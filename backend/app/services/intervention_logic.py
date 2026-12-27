"""Pre/post training-intervention analytics (pure logic).

Scores are assessment percentages, so differences are in percentage points (pp).
OBSERVED change only: an increase after training does not prove the training caused it (maturation, repeated testing,
participant selection and regression to the mean are all possible). A comparison cohort gives descriptive context; causal
claims would need random assignment or a properly designed comparison.
"""
from __future__ import annotations

from collections import defaultdict
from statistics import mean, median, pstdev
from typing import Dict, List, Optional

STABLE_BAND_PP = 2.0
BIN_EDGES = [-100, -20, -10, -5, -2, 2, 5, 10, 20, 100]
CAUSAL_NOTE = ("Pre/post differences describe observed change among participants. They do not show that the training caused the "
               "change; that needs a comparison group or a designed study.")


def _ci95(deltas: List[float]) -> Optional[List[float]]:
    n = len(deltas)
    if n < 3:
        return None
    from scipy.stats import t
    se = pstdev(deltas) * (n / (n - 1)) ** 0.5 / n ** 0.5
    h = float(t.ppf(0.975, n - 1)) * se
    m = mean(deltas)
    return [round(m - h, 2), round(m + h, 2)]


def summarize(rows: List[Dict]) -> Dict:
    """rows: [{student_id, department, batch, pre, post, completed, attendance}] (pre/post may be None)."""
    paired = [r for r in rows if r.get("pre") is not None and r.get("post") is not None]
    deltas = [r["post"] - r["pre"] for r in paired]
    pres = [r["pre"] for r in rows if r.get("pre") is not None]
    posts = [r["post"] for r in rows if r.get("post") is not None]
    dist = []
    for lo, hi in zip(BIN_EDGES[:-1], BIN_EDGES[1:]):
        label = f"{lo:+d} to {hi:+d}" if abs(lo) < 100 and abs(hi) < 100 else (f"< {hi:+d}" if lo == -100 else f"> {lo:+d}")
        dist.append({"range": label, "count": sum(1 for d in deltas if lo <= d < hi)})
    improved = sum(1 for d in deltas if d > STABLE_BAND_PP)
    declined = sum(1 for d in deltas if d < -STABLE_BAND_PP)
    done = [r for r in paired if r.get("completed")]
    return {
        "participants": len(rows), "with_pre": len(pres), "with_post": len(posts), "paired": len(paired),
        "missing_pre": len(rows) - len(pres), "missing_post": len(rows) - len(posts),
        "mean_pre": round(mean(pres), 2) if pres else None, "mean_post": round(mean(posts), 2) if posts else None,
        "mean_change_pp": round(mean(deltas), 2) if deltas else None, "median_change_pp": round(median(deltas), 2) if deltas else None,
        "ci95_mean_change_pp": _ci95(deltas), "improved": improved, "declined": declined, "stable": len(deltas) - improved - declined,
        "stable_band_pp": STABLE_BAND_PP, "distribution": dist,
        "completed_mean_change_pp": round(mean(r["post"] - r["pre"] for r in done), 2) if done else None,
        "completed_paired": len(done), "note": CAUSAL_NOTE,
    }


def group_by(rows: List[Dict], key: str) -> List[Dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[r.get(key)].append(r)
    out = []
    for k, rs in groups.items():
        s = summarize(rs)
        out.append({key: k, **{f: s[f] for f in ("participants", "paired", "mean_pre", "mean_post", "mean_change_pp", "improved", "stable", "declined")}})
    out.sort(key=lambda d: (d["mean_change_pp"] is None, -(d["mean_change_pp"] or 0)))
    return out


def with_comparison(participants: List[Dict], comparison: List[Dict]) -> Dict:
    """Descriptive context: change among non-participants measured over the same window."""
    p, c = summarize(participants), summarize(comparison)
    diff = None
    if p["mean_change_pp"] is not None and c["mean_change_pp"] is not None:
        diff = round(p["mean_change_pp"] - c["mean_change_pp"], 2)
    return {"participants": p, "comparison": c, "difference_in_mean_change_pp": diff,
            "note": CAUSAL_NOTE + " The comparison cohort is not randomly assigned, so the difference is descriptive."}
