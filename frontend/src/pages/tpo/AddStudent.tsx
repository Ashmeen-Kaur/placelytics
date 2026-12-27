import { CheckCircle2, Dices, ExternalLink, Plus, Trash2, UserPlus } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ScoreGauge } from "../../components/ScoreGauge";
import { ShapChart } from "../../components/ShapChart";
import { Badge, Card, EmptyState, Field, PageHeader, ProgressBar, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { analyticsApi, skillApi, studentApi } from "../../services";
import type { QuickAddResult, Skill } from "../../types";
import { bandTone, labelTone, pct } from "../../utils/format";

const CATS: [string, string][] = [["DSA", "DSA"], ["PYTHON", "Python"], ["SQL", "SQL"], ["MACHINE_LEARNING", "Machine Learning"], ["APTITUDE", "Aptitude"], ["COMMUNICATION", "Communication"], ["TECHNICAL_INTERVIEW", "Technical interview"], ["MOCK_INTERVIEW", "Mock interview"]];
const FIRST = ["Aarav", "Ishita", "Kabir", "Meher", "Rohan", "Tanya", "Harjot", "Sana", "Vivaan", "Diya", "Arjun", "Simran"];
const LAST = ["Sharma", "Kapoor", "Gill", "Verma", "Bansal", "Sethi", "Mehta", "Arora", "Khan", "Dhillon"];
const SKILL_PRESET = ["Python", "SQL", "DSA", "Machine Learning", "Communication", "Git", "Docker", "Problem Solving"];
type Kind = "strong" | "average" | "needs support";
const PRESETS: Record<Kind, { cgpa: number; resume: number; lo: number; hi: number; skillLo: number; skillHi: number }> = {
  strong: { cgpa: 8.8, resume: 82, lo: 78, hi: 92, skillLo: 75, skillHi: 92 },
  average: { cgpa: 7.4, resume: 64, lo: 55, hi: 72, skillLo: 50, skillHi: 70 },
  "needs support": { cgpa: 6.3, resume: 38, lo: 28, hi: 50, skillLo: 18, skillHi: 42 },
};
const rnd = (lo: number, hi: number) => Math.round(lo + Math.random() * (hi - lo));

interface SkillRow { skill_id: number; proficiency: number; target_level: number }

export default function AddStudent() {
  const filters = useAsync(() => analyticsApi.filters(), []);
  const catalog = useAsync(() => skillApi.catalog(), []);
  const [f, setF] = useState({ student_id: "", name: "", department: "CSE", batch: 2027, semester: 7, cgpa: 7.5, resume_score: 60, email: "", password: "" });
  const [scores, setScores] = useState<Record<string, number | "">>({});
  const [skills, setSkills] = useState<SkillRow[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<QuickAddResult | null>(null);
  const byId = useMemo(() => new Map<number, Skill>((catalog.data ?? []).map((s) => [s.id, s])), [catalog.data]);
  const departments = filters.data?.departments?.length ? filters.data.departments : ["CSE", "AIML", "Data Science", "IT", "ECE", "Electrical", "Mechanical", "Civil"];

  function applyPreset(kind: Kind, withIdentity = false) {
    const p = PRESETS[kind];
    const next: Record<string, number> = {};
    CATS.forEach(([k]) => { next[k] = rnd(p.lo, p.hi); });
    setScores(next);
    const wanted = (catalog.data ?? []).filter((s) => SKILL_PRESET.includes(s.name));
    setSkills(wanted.map((s) => ({ skill_id: s.id, proficiency: rnd(p.skillLo, p.skillHi), target_level: ["Python", "SQL", "DSA", "Communication"].includes(s.name) ? 80 : 75 })));
    setF((cur) => {
      const upd = { ...cur, cgpa: Math.round((p.cgpa + (Math.random() - 0.5) * 0.6) * 100) / 100, resume_score: p.resume + rnd(-5, 5) };
      if (withIdentity) {
        const first = FIRST[rnd(0, FIRST.length - 1)], last = LAST[rnd(0, LAST.length - 1)];
        const tag = String(rnd(100, 999));
        upd.name = `${first} ${last}`; upd.student_id = `LIVE2027${upd.department.replace(/[^A-Za-z]/g, "").slice(0, 3).toUpperCase()}${tag}`;
        upd.email = `${first}.${last}.${tag}@placelytics.demo`.toLowerCase(); upd.password = "Student@123";
      }
      return upd;
    });
  }
  function addSkill(id: number) { if (id && !skills.some((s) => s.skill_id === id)) setSkills([...skills, { skill_id: id, proficiency: 50, target_level: 75 }]); }
  function reset() { setResult(null); setErr(null); setScores({}); setSkills([]); setF({ ...f, student_id: "", name: "", email: "", password: "" }); }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    const clean: Record<string, number> = {};
    Object.entries(scores).forEach(([k, v]) => { if (v !== "" && v !== undefined) clean[k] = Number(v); });
    try {
      const r = await studentApi.quickAdd({ ...f, email: f.email.trim() || null, password: f.email.trim() ? f.password : null, scores: clean, skills });
      setResult(r);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }

  if (result) {
    const r = result.readiness;
    return (
      <>
        <PageHeader title={`${result.student.name} added`} subtitle={`${result.student.student_id} · ${result.student.department} · Batch ${result.student.batch} · saved with ${result.assessments_created} assessment score(s) and ${result.skills_added} skill(s)`}
          action={<div className="flex gap-2"><Link className="btn-ghost" to={`/tpo/students/${result.student.id}`}><ExternalLink className="h-4 w-4" />Open full profile</Link><button className="btn-primary" onClick={reset}><UserPlus className="h-4 w-4" />Add another student</button></div>} />
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="flex flex-col items-center gap-2 text-center">
              <ScoreGauge score={r.readiness.score} size={150} label="readiness" />
              <Badge tone={bandTone(r.readiness.band)}>{r.readiness.band}</Badge>
              <p className="mt-2 text-sm text-slate-500">ML placement probability</p>
              <p className="text-3xl font-semibold">{pct(r.prediction.probability, 0)}</p>
              <Badge tone={labelTone(r.prediction.label)}>{r.prediction.label ?? "Model unavailable"}</Badge>
              <p className="text-[11px] text-slate-500">Model {r.prediction.model_version ?? "n/a"} · snapshot saved to the audit trail</p>
              {result.login_created && <p className="mt-2 rounded-lg bg-emerald-50 p-2 text-xs text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300"><CheckCircle2 className="mr-1 inline h-3.5 w-3.5" />Login created - this student can sign in now.</p>}
            </Card>
            <Card className="lg:col-span-2">
              <SectionTitle title="Why this prediction?" subtitle="Feature contributions for this student (SHAP when available)" />
              {r.explanation ? <ShapChart explanation={r.explanation} top={8} /> : <EmptyState title="Explanation unavailable" hint={r.prediction.message ?? undefined} />}
            </Card>
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <SectionTitle title="Top company matches" subtitle="Rule-based eligibility and match score" />
              <ul className="divide-y divide-slate-200 dark:divide-slate-700/60">
                {result.company_fit.map(({ company, match }) => (
                  <li key={company.id} className="py-3"><div className="flex items-center justify-between gap-2"><div><Link className="font-medium hover:underline" to={`/tpo/companies/${company.id}`}>{company.name}</Link><span className="ml-2 text-xs text-slate-500">{company.role}</span></div><div className="flex items-center gap-2"><Badge tone={match.eligible ? "green" : "red"}>{match.eligible ? "Eligible" : "Not eligible"}</Badge><b>{match.overall_match.toFixed(0)}</b></div></div>
                    <div className="mt-1.5"><ProgressBar value={match.overall_match} color={match.eligible ? "#10b981" : "#94a3b8"} /></div><p className="mt-1 text-xs text-slate-500">{match.reasons[0]}</p></li>
                ))}
              </ul>
            </Card>
            <Card>
              <SectionTitle title="First recommendations" subtitle="Generated from this student's real data" />
              {result.recommendations.length === 0 ? <EmptyState title="No open recommendations" /> : (
                <ul className="space-y-3">{result.recommendations.map((x) => <li key={x.id} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-700/60"><div className="mb-1 flex gap-2"><Badge tone={x.priority_label === "High" ? "red" : x.priority_label === "Medium" ? "amber" : "slate"}>{x.priority_label}</Badge><Badge>{x.category}</Badge></div><p className="font-medium">{x.title}</p><p className="text-xs text-slate-500">{x.rationale}</p></li>)}</ul>
              )}
            </Card>
          </div>
          <p className="text-xs text-slate-500">Decision support only. Scores come from the values you just entered; they are not verified assessments.</p>
        </div>
      </>
    );
  }

  return (
    <>
      <PageHeader title="Add student" subtitle="Register a student with scores and skills and see the full analysis instantly."
        action={<div className="flex flex-wrap gap-2"><span className="self-center text-xs text-slate-500">Quick fill:</span>{(["strong", "average", "needs support"] as Kind[]).map((k) => <button key={k} type="button" className="btn-ghost !py-1 capitalize" onClick={() => applyPreset(k, true)}><Dices className="h-3.5 w-3.5" />{k}</button>)}</div>} />
      <form onSubmit={submit} className="space-y-6">
        <Card>
          <SectionTitle title="1. Profile" />
          <div className="grid gap-4 md:grid-cols-3">
            <Field label="Student ID"><input className="input" required minLength={3} value={f.student_id} onChange={(e) => setF({ ...f, student_id: e.target.value })} placeholder="LIVE2027CSE001" /></Field>
            <Field label="Full name"><input className="input" required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field label="Department"><select className="input" value={f.department} onChange={(e) => setF({ ...f, department: e.target.value })}>{departments.map((d) => <option key={d}>{d}</option>)}</select></Field>
            <Field label="Batch (graduation year)"><input type="number" className="input" min={2000} max={2100} value={f.batch} onChange={(e) => setF({ ...f, batch: Number(e.target.value) })} /></Field>
            <Field label="Semester"><input type="number" className="input" min={1} max={12} value={f.semester} onChange={(e) => setF({ ...f, semester: Number(e.target.value) })} /></Field>
            <Field label="CGPA (0-10)"><input type="number" step="0.01" className="input" min={0} max={10} required value={f.cgpa} onChange={(e) => setF({ ...f, cgpa: Number(e.target.value) })} /></Field>
            <Field label="Resume score (0-100, 0 = none)"><input type="number" className="input" min={0} max={100} value={f.resume_score} onChange={(e) => setF({ ...f, resume_score: Number(e.target.value) })} /></Field>
            <Field label="Login email (optional)"><input type="email" className="input" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} placeholder="leave empty for no login" /></Field>
            <Field label="Password (needed with email, min 8)"><input type="text" className="input" minLength={8} disabled={!f.email.trim()} required={!!f.email.trim()} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
          </div>
        </Card>
        <Card>
          <SectionTitle title="2. Assessment scores (%)" subtitle="Leave a box empty if the student has no result in that category yet." />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {CATS.map(([k, label]) => (
              <Field key={k} label={label}>
                <input type="number" min={0} max={100} className="input" value={scores[k] ?? ""} onChange={(e) => setScores({ ...scores, [k]: e.target.value === "" ? "" : Math.max(0, Math.min(100, Number(e.target.value))) })} placeholder="0-100" />
              </Field>
            ))}
          </div>
        </Card>
        <Card>
          <SectionTitle title="3. Skills" subtitle="Current proficiency against target level (0-100). Gaps drive recommendations."
            action={<select className="input !w-56" value={0} onChange={(e) => addSkill(Number(e.target.value))} aria-label="Add skill"><option value={0}>+ Add skill…</option>{(catalog.data ?? []).filter((c) => !skills.some((s) => s.skill_id === c.id)).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>} />
          {skills.length === 0 ? <EmptyState title="No skills added" hint="Use a Quick fill preset or add skills from the list." /> : (
            <div className="space-y-3">
              {skills.map((s, i) => (
                <div key={s.skill_id} className="grid items-center gap-3 md:grid-cols-[180px_1fr_110px_auto]">
                  <span className="text-sm font-medium">{byId.get(s.skill_id)?.name ?? `#${s.skill_id}`}</span>
                  <div className="flex items-center gap-3"><input type="range" min={0} max={100} value={s.proficiency} className="w-full accent-cyan-600" aria-label={`${byId.get(s.skill_id)?.name} proficiency`} onChange={(e) => setSkills(skills.map((x, j) => (j === i ? { ...x, proficiency: Number(e.target.value) } : x)))} /><span className="w-8 text-right text-sm">{s.proficiency}</span></div>
                  <input type="number" min={0} max={100} className="input" value={s.target_level} aria-label="Target level" onChange={(e) => setSkills(skills.map((x, j) => (j === i ? { ...x, target_level: Number(e.target.value) } : x)))} />
                  <button type="button" className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => setSkills(skills.filter((_, j) => j !== i))} aria-label="Remove skill"><Trash2 className="h-4 w-4" /></button>
                </div>
              ))}
            </div>
          )}
        </Card>
        {err && <p className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300" role="alert">{err}</p>}
        <div className="flex items-center justify-end gap-3">
          <span className="text-xs text-slate-500">Saved in one transaction; the readiness snapshot is stored with the model version.</span>
          <button className="btn-primary" disabled={busy}><Plus className="h-4 w-4" />{busy ? "Analysing…" : "Add student and analyse"}</button>
        </div>
      </form>
    </>
  );
}
