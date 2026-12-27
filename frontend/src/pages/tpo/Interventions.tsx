import { Download, Plus } from "lucide-react";
import { FormEvent, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Async, Badge, Card, EmptyState, Field, Modal, PageHeader, SectionTitle, StatCard } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { analyticsApi, interventionApi } from "../../services";
import type { InterventionDetail } from "../../types";
import { num } from "../../utils/format";

const CATS = ["DSA", "PYTHON", "SQL", "MACHINE_LEARNING", "APTITUDE", "COMMUNICATION", "TECHNICAL_INTERVIEW", "MOCK_INTERVIEW"];

function Detail({ id, onClose }: { id: number; onClose: () => void }) {
  const state = useAsync(() => interventionApi.detail(id), [id]);
  return (
    <Modal title="Intervention detail" onClose={onClose}>
      <Async state={state}>
        {(d: InterventionDetail) => (
          <div className="space-y-4 text-sm">
            <div><p className="text-base font-semibold">{d.name}</p><p className="text-xs text-slate-500">{d.skill_category.replace(/_/g, " ")} · {d.start_date} → {d.end_date}{d.department ? ` · ${d.department}` : ""}</p></div>
            <div className="grid grid-cols-3 gap-2 text-center">
              {[["Mean pre", num(d.summary.mean_pre)], ["Mean post", num(d.summary.mean_post)], ["Change (pp)", num(d.summary.mean_change_pp)]].map(([l, v]) => <div key={l} className="rounded-lg bg-slate-50 p-2 dark:bg-ink-700"><p className="text-[11px] uppercase text-slate-500">{l}</p><p className="text-lg font-semibold">{v}</p></div>)}
            </div>
            <p>Paired {d.summary.paired}/{d.summary.participants} · improved {d.summary.improved}, stable {d.summary.stable}, declined {d.summary.declined} (±{d.summary.stable_band_pp} pp = stable){d.summary.ci95_mean_change_pp ? ` · 95% CI ${d.summary.ci95_mean_change_pp[0]} to ${d.summary.ci95_mean_change_pp[1]}` : ""}</p>
            <p className="text-xs text-slate-500">Missing pre-assessment: {d.summary.missing_pre} · missing post-assessment: {d.summary.missing_post}</p>
            {d.comparison && <p className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-ink-700">Comparison cohort (non-participants, n={d.comparison.comparison.paired}): mean change {num(d.comparison.comparison.mean_change_pp)} pp. Difference {num(d.comparison.difference_in_mean_change_pp)} pp. {d.comparison.note}</p>}
            <div className="max-h-56 overflow-y-auto"><table className="w-full"><thead><tr><th className="th">Student</th><th className="th text-right">Pre</th><th className="th text-right">Post</th><th className="th text-right">Δ</th><th className="th">Done</th></tr></thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{d.participants.map((p) => <tr key={p.student_id}><td className="td">{p.student_name}<span className="text-xs text-slate-500"> {p.student_code}</span></td><td className="td text-right">{num(p.pre)}</td><td className="td text-right">{num(p.post)}</td><td className="td text-right">{p.pre !== null && p.post !== null ? (p.post - p.pre).toFixed(1) : "—"}</td><td className="td">{p.completed ? "✓" : ""}</td></tr>)}</tbody></table></div>
            <p className="text-xs text-slate-500">{d.summary.note}</p>
          </div>
        )}
      </Async>
    </Modal>
  );
}

export default function Interventions() {
  const { user } = useAuth();
  const canEdit = user?.role === "ADMIN" || user?.role === "TPO";
  const filters = useAsync(() => analyticsApi.filters(), []);
  const [department, setDepartment] = useState("");
  const [skill, setSkill] = useState("");
  const [batch, setBatch] = useState<number | "">("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const params = { department: department || undefined, skill: skill || undefined, batch, start: start || undefined, end: end || undefined };
  const data = useAsync(() => interventionApi.analytics(params), [department, skill, batch, start, end]);
  const list = useAsync(() => interventionApi.list(), []);
  const [detail, setDetail] = useState<number | null>(null);
  const [open, setOpen] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [f, setF] = useState({ name: "", skill_category: "SQL", department: "", start_date: "", end_date: "", description: "" });

  async function create(e: FormEvent) {
    e.preventDefault(); setErr(null);
    try { await interventionApi.create({ ...f, department: f.department || null }); setOpen(false); list.reload(); data.reload(); } catch (x) { setErr((x as Error).message); }
  }

  return (
    <>
      <PageHeader title="Training intervention analytics" subtitle="Observed pre/post assessment change for participants. Differences are descriptive, not proof of causation."
        action={<div className="flex gap-2"><button className="btn-ghost" onClick={() => interventionApi.exportCsv({ department: department || undefined, skill: skill || undefined, batch: batch || undefined, start: start || undefined, end: end || undefined }).catch((e) => setErr((e as Error).message))}><Download className="h-4 w-4" />Export CSV</button>
          {canEdit && <button className="btn-primary" onClick={() => { setOpen(true); setErr(null); }}><Plus className="h-4 w-4" />New intervention</button>}</div>} />
      {err && <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700" role="alert">{err}</p>}
      <Card className="mb-4">
        <div className="grid gap-3 md:grid-cols-5">
          <select className="input" value={department} onChange={(e) => setDepartment(e.target.value)} aria-label="Department"><option value="">All departments</option>{filters.data?.departments.map((d) => <option key={d}>{d}</option>)}</select>
          <select className="input" value={skill} onChange={(e) => setSkill(e.target.value)} aria-label="Skill"><option value="">All skills</option>{CATS.map((c) => <option key={c} value={c}>{c.replace(/_/g, " ")}</option>)}</select>
          <select className="input" value={batch} onChange={(e) => setBatch(e.target.value ? Number(e.target.value) : "")} aria-label="Cohort (batch)"><option value="">All cohorts</option>{filters.data?.batches.map((b) => <option key={b}>{b}</option>)}</select>
          <input type="date" className="input" value={start} onChange={(e) => setStart(e.target.value)} aria-label="From date" />
          <input type="date" className="input" value={end} onChange={(e) => setEnd(e.target.value)} aria-label="To date" />
        </div>
      </Card>
      <Async state={data}>
        {(d) => (
          <div className="space-y-6">
            <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">{d.data_label} {d.note}</p>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Participants" value={d.overall.participants} hint={`${d.overall.paired} with both pre and post`} />
              <StatCard label="Mean pre → post" value={`${num(d.overall.mean_pre, 1)} → ${num(d.overall.mean_post, 1)}`} hint="assessment %" />
              <StatCard label="Mean change" value={`${d.overall.mean_change_pp === null ? "—" : (d.overall.mean_change_pp > 0 ? "+" : "") + d.overall.mean_change_pp} pp`} hint={d.overall.ci95_mean_change_pp ? `95% CI ${d.overall.ci95_mean_change_pp[0]} to ${d.overall.ci95_mean_change_pp[1]}` : "CI needs ≥ 3 pairs"} />
              <StatCard label="Improved / stable / declined" value={`${d.overall.improved} / ${d.overall.stable} / ${d.overall.declined}`} hint={`missing pre ${d.overall.missing_pre} · missing post ${d.overall.missing_post}`} />
            </div>
            {d.overall.paired === 0 ? <Card><EmptyState title="No paired pre/post data for these filters" /></Card> : (
              <div className="grid gap-6 lg:grid-cols-2">
                <Card><SectionTitle title="Improvement distribution" subtitle="Participants by score change (percentage points)" />
                  <div style={{ height: 240 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={d.overall.distribution} margin={{ left: -15 }}><CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" vertical={false} /><XAxis dataKey="range" tick={{ fontSize: 10 }} interval={0} angle={-15} textAnchor="end" height={50} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="count" name="Students" radius={[4, 4, 0, 0]}>{d.overall.distribution.map((x, i) => <Cell key={i} fill={x.range.startsWith("-") || x.range.startsWith("<") ? "#ef4444" : "#10b981"} />)}</Bar></BarChart></ResponsiveContainer></div></Card>
                <Card><SectionTitle title="Mean change by intervention" subtitle="Percentage points, pre → post" />
                  <div style={{ height: 240 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={d.by_intervention.map((g) => ({ name: String(g.intervention), change: g.mean_change_pp ?? 0 }))} layout="vertical" margin={{ left: 40 }}><CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" horizontal={false} /><XAxis type="number" tick={{ fontSize: 11 }} /><YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 10 }} /><Tooltip /><Bar dataKey="change" name="Mean change (pp)" fill="#06b6d4" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer></div></Card>
                <Card><SectionTitle title="Skill-wise" />
                  <div style={{ height: 240 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={d.by_skill.map((g) => ({ name: String(g.skill).replace(/_/g, " "), Pre: g.mean_pre ?? 0, Post: g.mean_post ?? 0 }))} margin={{ left: -15 }}><CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 10 }} /><YAxis domain={[0, 100]} tick={{ fontSize: 11 }} /><Tooltip /><Legend /><Bar dataKey="Pre" fill="#94a3b8" radius={[4, 4, 0, 0]} /><Bar dataKey="Post" fill="#06b6d4" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></Card>
                <Card className="overflow-x-auto"><SectionTitle title="Department-wise" /><table className="w-full"><thead><tr><th className="th">Department</th><th className="th text-right">n</th><th className="th text-right">Pre</th><th className="th text-right">Post</th><th className="th text-right">Change</th></tr></thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{d.by_department.map((g) => <tr key={String(g.department)}><td className="td font-medium">{String(g.department)}</td><td className="td text-right">{g.paired}</td><td className="td text-right">{num(g.mean_pre)}</td><td className="td text-right">{num(g.mean_post)}</td><td className="td text-right">{num(g.mean_change_pp)}</td></tr>)}</tbody></table></Card>
              </div>
            )}
          </div>
        )}
      </Async>
      <Card className="mt-6 overflow-x-auto">
        <SectionTitle title="Interventions" subtitle="Click a row for participants, missing data and the comparison cohort" />
        <Async state={list}>
          {(rows) => rows.length === 0 ? <EmptyState title="No interventions recorded" /> : (
            <table className="w-full"><thead><tr><th className="th">Name</th><th className="th">Skill</th><th className="th">Dates</th><th className="th text-right">Participants</th><th className="th text-right">Change (pp)</th></tr></thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{rows.map((r) => <tr key={r.id} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-ink-700/60" onClick={() => setDetail(r.id)}><td className="td font-medium">{r.name}</td><td className="td"><Badge>{r.skill_category.replace(/_/g, " ")}</Badge></td><td className="td text-xs text-slate-500">{r.start_date} → {r.end_date}</td><td className="td text-right">{r.participants}</td><td className="td text-right">{num(r.mean_change_pp)}</td></tr>)}</tbody></table>
          )}
        </Async>
      </Card>
      {detail !== null && <Detail id={detail} onClose={() => setDetail(null)} />}
      {open && (
        <Modal title="New intervention" onClose={() => setOpen(false)}>
          <form onSubmit={create} className="space-y-3">
            <Field label="Name"><input className="input" required minLength={3} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Target skill"><select className="input" value={f.skill_category} onChange={(e) => setF({ ...f, skill_category: e.target.value })}>{CATS.map((c) => <option key={c} value={c}>{c.replace(/_/g, " ")}</option>)}</select></Field>
              <Field label="Department (optional)"><select className="input" value={f.department} onChange={(e) => setF({ ...f, department: e.target.value })}><option value="">All</option>{filters.data?.departments.map((d) => <option key={d}>{d}</option>)}</select></Field>
              <Field label="Start date"><input type="date" required className="input" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
              <Field label="End date"><input type="date" required className="input" value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Field>
            </div>
            <Field label="Description"><textarea className="input" rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
            <p className="text-xs text-slate-500">Participants are added through the API (<code>POST /api/interventions/{"{id}"}/participants</code>) or by CSV; pre/post assessments are linked from existing assessment records.</p>
            {err && <p className="text-sm text-rose-600">{err}</p>}
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary">Create</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}
