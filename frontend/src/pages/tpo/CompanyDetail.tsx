import { ArrowLeft, CheckCircle2, ChevronDown, ChevronUp, Download, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Async, Badge, Card, EmptyState, ErrorState, PageHeader, ProgressBar, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { companyApi, dataApi, outcomeApi } from "../../services";
import type { MatchResult } from "../../types";
import { num } from "../../utils/format";

function Row({ m, companyId, canEdit, status, onStatus }: { m: MatchResult; companyId: number; canEdit: boolean; status: string | undefined; onStatus: (sid: number, st: string) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <tr className="cursor-pointer hover:bg-slate-50 dark:hover:bg-ink-700/60" onClick={() => setOpen(!open)}>
        <td className="td"><Link to={`/tpo/students/${m.student_id}`} onClick={(e) => e.stopPropagation()} className="font-medium hover:underline">{m.student_name}</Link><p className="text-xs text-slate-500">{m.student_code} · {m.department} · {m.batch}</p></td>
        <td className="td">{m.cgpa.toFixed(2)}</td>
        <td className="td">{num(m.readiness_score, 1)}</td>
        <td className="td">{m.skill_match.toFixed(0)}%</td>
        <td className="td w-40"><div className="flex items-center gap-2"><ProgressBar value={m.overall_match} color="#06b6d4" /><b className="w-10 text-right text-sm">{m.overall_match.toFixed(0)}</b></div></td>
        <td className="td"><div className="flex flex-wrap items-center gap-1">{m.eligible ? <Badge tone="green">Eligible</Badge> : <Badge tone="red">Not eligible</Badge>}{!m.meets_readiness && <Badge tone="amber">Below readiness min.</Badge>}</div></td>
        <td className="td" onClick={(e) => e.stopPropagation()}>{canEdit ? <select className="input !w-32 !py-1 text-xs" value={status ?? ""} aria-label={`Outcome for ${m.student_name}`} onChange={(e) => e.target.value && onStatus(m.student_id, e.target.value)}><option value="">Not recorded</option>{["APPLIED", "SHORTLISTED", "INTERVIEW", "SELECTED", "REJECTED"].map((x) => <option key={x}>{x}</option>)}</select> : (status ?? "—")}</td>
        <td className="td text-slate-400">{open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}</td>
      </tr>
      {open && (
        <tr className="bg-slate-50 dark:bg-ink-700/40"><td colSpan={8} className="px-4 py-3">
          <div className="grid gap-4 md:grid-cols-2">
            <ul className="space-y-1 text-sm">{m.reasons.map((r, i) => <li key={i} className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />{r}</li>)}
              {m.improvements.length > 0 && <li className="pt-2 text-xs font-semibold uppercase text-slate-500">Improvement opportunities</li>}{m.improvements.map((r, i) => <li key={`i${i}`} className="text-slate-600 dark:text-slate-300">• {r}</li>)}</ul>
            <div><p className="label">Score breakdown</p>{Object.entries(m.breakdown).map(([k, v]) => <div key={k} className="flex justify-between text-sm"><span className="capitalize">{k} <span className="text-xs text-slate-400">({(v.weight * 100).toFixed(0)}%)</span></span><span>{v.component.toFixed(0)} → <b>{v.points.toFixed(1)}</b></span></div>)}</div>
          </div></td></tr>
      )}
    </>
  );
}

export default function CompanyDetail() {
  const { id } = useParams();
  const cid = Number(id);
  const nav = useNavigate();
  const { user } = useAuth();
  const canEdit = user?.role === "ADMIN" || user?.role === "TPO";
  const [onlyEligible, setOnlyEligible] = useState(true);
  const [minMatch, setMinMatch] = useState(0);
  const [err, setErr] = useState<string | null>(null);
  const company = useAsync(() => companyApi.get(cid), [cid]);
  const outcomes = useAsync(() => outcomeApi.list(cid), [cid]);
  const statusMap: Record<number, string> = Object.fromEntries((outcomes.data ?? []).map((o) => [o.student_id, o.status]));
  async function setOutcome(sid: number, st: string) { try { await outcomeApi.set(cid, sid, st); outcomes.reload(); } catch (e) { setErr((e as Error).message); } }
  const matches = useAsync(() => companyApi.matches(cid, { only_eligible: onlyEligible, min_match: minMatch, limit: 100 }), [cid, onlyEligible, minMatch]);
  if (!Number.isInteger(cid) || cid <= 0) return <ErrorState message="Invalid company id" />;

  async function remove() {
    if (!window.confirm("Delete this company?")) return;
    try { await companyApi.remove(cid); nav("/tpo/companies"); } catch (e) { setErr((e as Error).message); }
  }

  return (
    <>
      <Link to="/tpo/companies" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-600"><ArrowLeft className="h-4 w-4" />Back to companies</Link>
      <Async state={company}>
        {(c) => (
          <>
            <PageHeader title={c.name} subtitle={`${c.industry} · ${c.role}`} action={canEdit ? <button className="btn-ghost text-rose-600" onClick={remove}><Trash2 className="h-4 w-4" />Delete</button> : undefined} />
            {err && <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700" role="alert">{err}</p>}
            <div className="mb-6 grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <SectionTitle title="Role description" />
                <p className="text-sm text-slate-600 dark:text-slate-300">{c.description || "No description provided."}</p>
              </Card>
              <Card>
                <SectionTitle title="Requirements" />
                <p className="text-sm">Minimum CGPA: <b>{c.minimum_cgpa.toFixed(1)}</b></p><p className="text-sm">Minimum readiness: <b>{c.minimum_readiness ? c.minimum_readiness.toFixed(0) : "none"}</b></p>
                <p className="label mt-3">Required skills</p><div className="flex flex-wrap gap-1.5">{c.required_skills.length ? c.required_skills.map((s) => <Badge key={s} tone="blue">{s}</Badge>) : <span className="text-sm text-slate-500">None</span>}</div>
                <p className="label mt-3">Preferred skills</p><div className="flex flex-wrap gap-1.5">{c.preferred_skills.length ? c.preferred_skills.map((s) => <Badge key={s}>{s}</Badge>) : <span className="text-sm text-slate-500">None</span>}</div>
              </Card>
            </div>
          </>
        )}
      </Async>
      <Card className="overflow-x-auto">
        <SectionTitle title="Matching students" subtitle="Current batches only. Click a row to see why a student matches."
          action={
            <div className="flex items-center gap-3 text-sm">
              <label className="flex items-center gap-2"><input type="checkbox" checked={onlyEligible} onChange={(e) => setOnlyEligible(e.target.checked)} />Eligible only</label>
              <label className="flex items-center gap-2">Min match<input type="number" min={0} max={100} className="input !w-20" value={minMatch} onChange={(e) => setMinMatch(Math.max(0, Math.min(100, Number(e.target.value) || 0)))} /></label>
            </div>
          } />
        <Async state={matches}>
          {(m) => (
            <>
              <div className="mb-3 flex justify-end"><button className="btn-ghost !py-1" onClick={() => dataApi.exportMatches(cid).catch((e) => setErr((e as Error).message))}><Download className="h-3.5 w-3.5" />Export CSV</button></div>
              <p className="mb-3 text-xs text-slate-500">{m.eligible_count} of {m.total_candidates} current students are eligible. Overall match = {Object.entries(m.weights).map(([k, w]) => `${(w * 100).toFixed(0)}% ${k}`).join(" + ")} (company-configurable). Eligibility and ranking are decision support, not hiring decisions. Recorded outcomes are for reporting and are not used to train the model.</p>
              {m.matches.length === 0 ? <EmptyState title="No students match" hint="Relax the filters or lower the minimum match." /> : (
                <table className="w-full">
                  <thead><tr><th className="th">Student</th><th className="th">CGPA</th><th className="th">Readiness</th><th className="th">Skill match</th><th className="th">Overall</th><th className="th">Eligibility</th><th className="th">Outcome (reporting only)</th><th className="th" /></tr></thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{m.matches.map((x) => <Row key={x.student_id} m={x} companyId={cid} canEdit={canEdit} status={statusMap[x.student_id]} onStatus={setOutcome} />)}</tbody>
                </table>
              )}
            </>
          )}
        </Async>
      </Card>
    </>
  );
}
