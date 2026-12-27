"""Reproducible experiments -> results/experiments.json and docs/EXPERIMENT_RESULTS.md

    python -m scripts.run_experiments

Every number written to the report is computed here from the generated synthetic data, authored synthetic resumes and the
synthetic knowledge corpus. Nothing is hand-entered. Items that need a running database/LLM are listed as PENDING.
"""
import io
import json
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from ml.config import DATASET_PATH, FEATURE_COLUMNS, ROOT, TARGET
from ml.preprocessing.pipeline import load_dataset, split_features_target, train_val_test_split, validate_dataset
from ml.readiness import compute_readiness
from ml.training.train import train_candidate
from app.services import intervention_logic as il, rag_logic, recommendation_logic as reco, resume_logic as rl

SEEDS = [11, 22, 33, 44, 55]
OUT_JSON, OUT_MD = ROOT / "results" / "experiments.json", ROOT / "docs" / "EXPERIMENT_RESULTS.md"


def exp_models():
    per = {}
    with tempfile.TemporaryDirectory() as tmp:
        for seed in SEEDS:
            res = train_candidate(out_root=Path(tmp), seed=seed)
            m = res["metrics"]
            per.setdefault("baseline", []).append(m["baseline"]["test"])
            for name, r in m["models"].items():
                per.setdefault(name, []).append(r["test"])
            per.setdefault("_selected", []).append(res["algorithm"])
    summary = {}
    for name, rows in per.items():
        if name == "_selected":
            continue
        summary[name] = {k: {"mean": round(float(np.mean([r[k] for r in rows])), 3), "std": round(float(np.std([r[k] for r in rows])), 3)}
                         for k in ("accuracy", "precision", "recall", "f1", "roc_auc")}
    return {"seeds": SEEDS, "test_metrics_mean_std": summary, "selected_per_seed": per["_selected"], "test_rows_per_seed": per["baseline"][0]["n"]}


def exp_readiness_vs_ml():
    df = validate_dataset(load_dataset())
    X, y = split_features_target(df)
    Xtr, Xva, Xte, ytr, yva, yte = train_val_test_split(X, y)
    from ml.inference import load_bundle
    b = load_bundle()
    ready = np.array([compute_readiness(r.to_dict())["score"] for _, r in Xte.iterrows()])
    prob = b["pipeline"].predict_proba(Xte)[:, 1]
    sel = b["model_name"]
    # error analysis on the test split
    pred = (prob >= 0.5).astype(int)
    Z = (Xte - Xtr.mean()) / (Xtr.std() + 1e-9)
    def contrast(mask_a, mask_b):
        if mask_a.sum() == 0 or mask_b.sum() == 0:
            return []
        d = (Z[mask_a].mean() - Z[mask_b].mean()).sort_values(key=abs, ascending=False).head(3)
        return [{"feature": k, "standardised_diff": round(float(v), 2)} for k, v in d.items()]
    yv = yte.values
    fn, tp, fp, tn = (pred == 0) & (yv == 1), (pred == 1) & (yv == 1), (pred == 1) & (yv == 0), (pred == 0) & (yv == 0)
    return {"test_rows": int(len(yte)), "model": sel,
            "readiness_score_auc_for_outcome": round(float(roc_auc_score(yte, ready)), 3), "ml_probability_auc_for_outcome": round(float(roc_auc_score(yte, prob)), 3),
            "spearman_readiness_vs_probability": round(float(spearmanr(ready, prob).correlation), 3),
            "error_analysis": {"false_negatives": int(fn.sum()), "false_positives": int(fp.sum()),
                               "false_negatives_differ_from_true_positives_on": contrast(fn, tp),
                               "false_positives_differ_from_true_negatives_on": contrast(fp, tn)},
            "note": "Readiness is rule-based and never saw outcomes; the ML probability is learned from them. Test split overlaps neither model training rows."}


def exp_recommendations(n=200, seed=7):
    rng = np.random.default_rng(seed)
    names = ["Python", "SQL", "DSA", "Machine Learning", "Docker", "Git", "Java", "AWS"]
    hits1 = hits3 = 0
    gaps, prios = [], []
    sk = reco.SKILL_CATEGORY
    for _ in range(n):
        injected = str(rng.choice(names))
        skills = []
        for nm in names:
            target = 80.0
            prof = float(rng.uniform(70, 85)) if nm != injected else float(rng.uniform(15, 45))   # one genuinely weak skill
            skills.append({"name": nm, "proficiency": prof, "target_level": target})
        ctx = {"skills": skills, "assessment_avg": {}, "assessment_counts": {c: 1 for c in reco.CATEGORY_LABEL}, "projects": [{"title": "x", "technology_stack": " ".join(names)}],
               "company_fits": [], "resume_score": 60.0, "improvement_rate": 0.0}
        recs = [r for r in reco.generate(ctx, {"max_recommendations": 50}) if r["category"] == "SKILL"]
        top = [r["skill"] for r in recs[:3]]
        hits1 += int(bool(recs) and recs[0]["skill"] == injected)
        hits3 += int(injected in top)
        gaps += [r["gap"] for r in recs]
        prios += [r["priority"] for r in recs]
    return {"profiles": n, "protocol": "Each synthetic profile has exactly one injected weak skill (proficiency 15-45 vs target 80); others are near target.",
            "injected_skill_ranked_first": round(hits1 / n, 3), "injected_skill_in_top3": round(hits3 / n, 3), "random_baseline_top3": round(3 / len(names), 3),
            "spearman_gap_vs_priority": round(float(spearmanr(gaps, prios).correlation), 3)}


def exp_resume():
    data = json.loads((ROOT / "data" / "eval" / "resumes.json").read_text(encoding="utf-8"))["resumes"]
    tp = fp = fn = 0
    per = []
    for r in data:
        pred, truth = set(rl.detect_skills(r["text"])), set(r["skills"])
        tp += len(pred & truth); fp += len(pred - truth); fn += len(truth - pred)
        per.append({"id": r["id"], "missed": sorted(truth - pred), "extra": sorted(pred - truth)})
    p, rec = tp / max(1, tp + fp), tp / max(1, tp + fn)
    out = {"resumes": len(data), "skill_precision": round(p, 3), "skill_recall": round(rec, 3), "skill_f1": round(2 * p * rec / max(1e-9, p + rec), 3), "per_resume_errors": per}
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        ok = 0
        for r in data:
            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=A4)
            y = 800
            for line in r["text"].splitlines():
                c.drawString(40, y, line[:110]); y -= 14
            c.save()
            pages = rl.extract_pdf_pages(buf.getvalue())
            ok += int(set(rl.detect_skills("\n".join(pages))) == set(rl.detect_skills(r["text"])))
        out["pdf_roundtrip_identical_skill_sets"] = f"{ok}/{len(data)}"
    except ImportError:
        out["pdf_roundtrip_identical_skill_sets"] = "PENDING (reportlab not installed)"
    out["limitations"] = "Keyword/alias matching only; recall depends on the alias list; scanned PDFs return no text (no OCR)."
    return out


def exp_retrieval():
    items = []
    for f in sorted((ROOT / "data" / "knowledge").glob("*.md")):
        text = f.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").replace(" (SYNTHETIC SAMPLE)", "").strip()
        for c in rag_logic.chunk_pages([(None, text)]):
            items.append({**c, "title": title})
    idx = rag_logic.VectorIndex().fit(items)
    qs = json.loads((ROOT / "data" / "eval" / "retrieval_questions.json").read_text(encoding="utf-8"))
    h1 = h3 = 0
    rr = []
    misses = []
    for q in qs:
        res = idx.search(q["q"], k=5, min_score=0.0)
        titles = []
        for r in res:
            if r["title"] not in titles:
                titles.append(r["title"])
        rank = titles.index(q["expected"]) + 1 if q["expected"] in titles else None
        h1 += int(rank == 1); h3 += int(rank is not None and rank <= 3); rr.append(1 / rank if rank else 0.0)
        if rank != 1:
            misses.append({"question": q["q"], "expected": q["expected"], "got": titles[:3]})
    n = len(qs)
    return {"questions": n, "documents": len({i["title"] for i in items}), "chunks": len(items), "hit_at_1": round(h1 / n, 3), "hit_at_3": round(h3 / n, 3),
            "mrr": round(float(np.mean(rr)), 3), "retrieval": "TF-IDF (1-2 grams) cosine; no neural embeddings", "misses": misses,
            "caveat": "Small synthetic corpus and questions written by the project author; results show the harness works, not general retrieval quality."}


def exp_interventions():
    root = ROOT / "data" / "synthetic"
    ivs = pd.read_csv(root / "interventions.csv")
    parts = pd.read_csv(root / "intervention_participants.csv")
    ass = pd.read_csv(root / "assessments.csv", parse_dates=["assessment_date"])
    studs = pd.read_csv(root / "students.csv").set_index("student_id")
    ass["pct"] = 100 * ass["score"] / ass["max_score"]
    out = []
    for iv in ivs.itertuples():
        start, end = pd.Timestamp(iv.start_date), pd.Timestamp(iv.end_date)
        p = parts[parts["intervention"] == iv.name]
        rows = []
        for r in p.itertuples():
            a = ass[(ass.student_id == r.student_id) & (ass.category == iv.skill_category)]
            pre = a[(a.assessment_type == "INTERVENTION_PRE") & (a.assessment_date == pd.Timestamp(r.pre_date))]["pct"]
            post = a[(a.assessment_type == "INTERVENTION_POST") & (a.assessment_date == pd.Timestamp(r.post_date))]["pct"]
            rows.append({"pre": float(pre.iloc[0]) if len(pre) else None, "post": float(post.iloc[0]) if len(post) else None, "completed": bool(r.completed)})
        ctrl = []
        part_ids = set(p.student_id)
        cat = ass[(ass.category == iv.skill_category) & (ass.assessment_type == "QUIZ")]
        for sid, g in cat.groupby("student_id"):
            if sid in part_ids:
                continue
            pre = g[(g.assessment_date <= start) & (g.assessment_date >= start - pd.Timedelta(days=90))]
            post = g[(g.assessment_date >= end) & (g.assessment_date <= end + pd.Timedelta(days=90))]
            if len(pre) and len(post) and int(studs.loc[sid, "is_current"]):
                ctrl.append({"pre": float(pre.sort_values("assessment_date").iloc[-1]["pct"]), "post": float(post.sort_values("assessment_date").iloc[0]["pct"])})
        s = il.summarize(rows)
        c = il.summarize(ctrl) if ctrl else None
        out.append({"intervention": iv.name, "skill": iv.skill_category, "participants": s["participants"], "paired": s["paired"], "mean_pre": s["mean_pre"],
                    "mean_post": s["mean_post"], "mean_change_pp": s["mean_change_pp"], "ci95": s["ci95_mean_change_pp"], "improved": s["improved"], "stable": s["stable"],
                    "declined": s["declined"], "comparison_n": c["paired"] if c else 0, "comparison_mean_change_pp": c["mean_change_pp"] if c else None})
    return {"data": "SYNTHETIC (generator effect sizes: SQL +9, DSA +7, Python +11, Communication +1.5, Mock +4, ML -0.5, scaled by attendance)",
            "interventions": out, "note": il.CAUSAL_NOTE}


PENDING = [
    "End-to-end API workflow tests (need FastAPI/SQLAlchemy installed): written in backend/tests but not executed in the build sandbox.",
    "LLM answer quality / faithfulness: requires a configured provider key; harness not run.",
    "Neural-embedding retrieval comparison: not implemented (TF-IDF only).",
    "Evaluation on real anonymised placement data: no such dataset available.",
]


def md(res):
    L = ["# Experiment results (generated by `python -m scripts.run_experiments`)", "",
         f"Generated: {res['generated']} · Python {res['python']} · all data SYNTHETIC. These numbers demonstrate the pipelines, not real-world performance.", ""]
    m = res["models"]
    L += ["## 1. Baseline vs trained models", f"Mean ± std over {len(m['seeds'])} random splits (seeds {m['seeds']}); {m['test_rows_per_seed']} test rows each.", "",
          "| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |", "|---|---|---|---|---|---|"]
    for name, v in m["test_metrics_mean_std"].items():
        L.append(f"| {name} | " + " | ".join(f"{v[k]['mean']:.3f} ± {v[k]['std']:.3f}" for k in ("accuracy", "precision", "recall", "f1", "roc_auc")) + " |")
    L += ["", f"Model selected per seed (validation ROC-AUC): {m['selected_per_seed']}", ""]
    r = res["readiness_vs_ml"]
    L += ["## 2. Readiness score vs ML probability and error analysis", f"Test rows: {r['test_rows']} (selected model: {r['model']}).", "",
          f"* Readiness score alone, ROC-AUC for the outcome: **{r['readiness_score_auc_for_outcome']}**", f"* ML probability, ROC-AUC: **{r['ml_probability_auc_for_outcome']}**",
          f"* Spearman correlation readiness vs probability: **{r['spearman_readiness_vs_probability']}**", f"* False negatives: {r['error_analysis']['false_negatives']}, false positives: {r['error_analysis']['false_positives']}",
          f"* False negatives differ most from true positives on: {r['error_analysis']['false_negatives_differ_from_true_positives_on']}",
          f"* False positives differ most from true negatives on: {r['error_analysis']['false_positives_differ_from_true_negatives_on']}", "", r["note"], ""]
    c = res["recommendations"]
    L += ["## 3. Recommendation quality (synthetic injected-gap test)", c["protocol"], "",
          f"* Injected weak skill ranked first: **{c['injected_skill_ranked_first']}** (n={c['profiles']})", f"* In top 3: **{c['injected_skill_in_top3']}** vs random baseline {c['random_baseline_top3']}",
          f"* Spearman(gap, priority): {c['spearman_gap_vs_priority']}", ""]
    q = res["resume"]
    L += ["## 4. Resume skill extraction (authored synthetic resumes)", f"{q['resumes']} resumes · precision **{q['skill_precision']}** · recall **{q['skill_recall']}** · F1 **{q['skill_f1']}** · PDF round-trip identical skill sets: {q['pdf_roundtrip_identical_skill_sets']}", "",
          f"Per-resume errors: {q['per_resume_errors']}", "", q["limitations"], ""]
    g = res["retrieval"]
    L += ["## 5. Retrieval evaluation", f"{g['questions']} questions over {g['documents']} documents / {g['chunks']} chunks ({g['retrieval']}). hit@1 **{g['hit_at_1']}**, hit@3 **{g['hit_at_3']}**, MRR **{g['mrr']}**.", "",
          f"Misses: {g['misses']}", "", g["caveat"], ""]
    t = res["interventions"]
    L += ["## 6. Intervention analytics example", t["data"], "", "| Intervention | n | paired | mean pre | mean post | change (pp) | 95% CI | improved/stable/declined | comparison n | comparison change |", "|---|---|---|---|---|---|---|---|---|---|"]
    for i in t["interventions"]:
        L.append(f"| {i['intervention']} | {i['participants']} | {i['paired']} | {i['mean_pre']} | {i['mean_post']} | {i['mean_change_pp']} | {i['ci95']} | {i['improved']}/{i['stable']}/{i['declined']} | {i['comparison_n']} | {i['comparison_mean_change_pp']} |")
    L += ["", t["note"], "", "## 7. Pending / not evaluated"] + [f"* {p}" for p in PENDING] + [""]
    return "\n".join(L)


def main():
    t0 = time.time()
    res = {"generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "python": sys.version.split()[0], "models": exp_models(),
           "readiness_vs_ml": exp_readiness_vs_ml(), "recommendations": exp_recommendations(), "resume": exp_resume(), "retrieval": exp_retrieval(),
           "interventions": exp_interventions(), "pending": PENDING}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    OUT_MD.write_text(md(res), encoding="utf-8")
    print(f"Wrote {OUT_JSON} and {OUT_MD} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
