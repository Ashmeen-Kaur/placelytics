import { FileText, Sparkles, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Async, Badge, Card, EmptyState, PageHeader, ProgressBar, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { companyApi, resumeApi } from "../../services";
import type { ResumeAnalysis, ResumeRecord } from "../../types";
import { shortDate } from "../../utils/format";

function Analysis({ a, onLlm }: { a: ResumeAnalysis; onLlm: (id: number) => void }) {
  const r = a.result;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3"><Badge tone="blue">Rule-based text analysis</Badge><span className="text-sm text-slate-500">{a.target ? `Target: ${a.target}` : "General analysis"} · {shortDate(a.created_at)}</span><span className="ml-auto text-2xl font-semibold">{a.overall.toFixed(0)}<span className="text-sm text-slate-500">/100</span></span></div>
      <p className="text-xs text-slate-500">{r.disclaimer}</p>
      <div className="grid gap-4 md:grid-cols-2">
        <div><p className="label">Score breakdown</p>{Object.entries(r.scores).map(([k, v]) => v === null ? null : <div key={k} className="mb-2"><div className="flex justify-between text-sm"><span className="capitalize">{k.replace("_", " ")} <span className="text-xs text-slate-400">({((r.weights_used[k] ?? 0) * 100).toFixed(0)}%)</span></span><span>{v.toFixed(0)}</span></div><ProgressBar value={v} /></div>)}</div>
        <div className="space-y-3">
          <div><p className="label">Detected skills</p><div className="flex flex-wrap gap-1.5">{a.parsed.detected_skills.length ? a.parsed.detected_skills.map((s) => <Badge key={s} tone="blue">{s}</Badge>) : <span className="text-sm text-slate-500">None found</span>}</div></div>
          {a.target && <><div><p className="label">Required skills found</p><div className="flex flex-wrap gap-1.5">{r.required_found.map((s) => <Badge key={s} tone="green">{s}</Badge>)}{!r.required_found.length && <span className="text-sm text-slate-500">None</span>}</div></div>
            <div><p className="label">Required skills not found in the text</p><div className="flex flex-wrap gap-1.5">{r.required_missing.map((s) => <Badge key={s} tone="red">{s}</Badge>)}{!r.required_missing.length && <span className="text-sm text-slate-500">None</span>}</div></div>
            <div><p className="label">Weakly evidenced (listed, but not in any project/experience)</p><div className="flex flex-wrap gap-1.5">{r.weakly_evidenced.map((s) => <Badge key={s} tone="amber">{s}</Badge>)}{!r.weakly_evidenced.length && <span className="text-sm text-slate-500">None</span>}</div></div></>}
        </div>
      </div>
      <div><p className="label">Project evidence</p>{a.parsed.projects.length ? <ul className="space-y-1 text-sm">{a.parsed.projects.map((p, i) => <li key={i}>• {p}</li>)}</ul> : <p className="text-sm text-slate-500">No project entries were detected.</p>}</div>
      <div><p className="label">Suggestions</p><ul className="space-y-1 text-sm">{r.suggestions.map((s, i) => <li key={i}>• {s}</li>)}{!r.suggestions.length && <li className="text-slate-500">No suggestions - structure looks complete.</li>}</ul></div>
      <div className="rounded-lg bg-slate-50 p-3 dark:bg-ink-700">
        <div className="flex items-center justify-between"><p className="label !mb-0">AI-generated feedback (separate from the scores)</p>{!a.llm_feedback && <button className="btn-ghost !py-1" onClick={() => onLlm(a.id)}><Sparkles className="h-4 w-4" />Generate</button>}</div>
        {a.llm_feedback ? <p className="mt-2 whitespace-pre-wrap text-sm">{a.llm_feedback}</p> : <p className="mt-2 text-xs text-slate-500">Optional. Requires an LLM provider to be configured; scores above never depend on it.</p>}
      </div>
    </div>
  );
}

export default function ResumePage() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const resumes = useAsync(() => resumeApi.list(sid), [sid]);
  const companies = useAsync(() => companyApi.list(), []);
  const [selected, setSelected] = useState<ResumeRecord | null>(null);
  const [company, setCompany] = useState<number>(0);
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  if (!sid) return <EmptyState title="No student profile is linked to this account" />;

  async function pick(r: ResumeRecord) {
    setSelected(r); setAnalysis(null); setMsg(null);
    if (r.extraction_status === "OK") { try { const list = await resumeApi.analyses(r.id); setAnalysis(list[0] ?? null); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } }
  }
  async function upload(file: File | undefined) {
    if (!file) return;
    setBusy(true); setMsg(null);
    try { const r = await resumeApi.upload(file); setMsg({ ok: r.extraction_status === "OK", text: r.extraction_status === "OK" ? "Resume uploaded and analysed." : r.extraction_message ?? "No text found." }); resumes.reload(); await pick(r); }
    catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); if (fileRef.current) fileRef.current.value = ""; }
  }
  async function run() {
    if (!selected) return;
    setBusy(true); setMsg(null);
    try { setAnalysis(await resumeApi.analyze(selected.id, company || undefined)); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); }
  }
  async function llm(id: number) { try { setAnalysis(await resumeApi.llmFeedback(id)); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } }
  async function remove(r: ResumeRecord) {
    if (!window.confirm(`Delete ${r.filename} and its analyses?`)) return;
    try { await resumeApi.remove(r.id); if (selected?.id === r.id) { setSelected(null); setAnalysis(null); } resumes.reload(); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); }
  }

  return (
    <>
      <PageHeader title="Resume analysis" subtitle="Upload a text-based PDF. The analysis is rule-based: it only reports what is actually written in your resume." />
      {msg && <p className={`mb-4 rounded-lg p-3 text-sm ${msg.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`} role="alert">{msg.text}</p>}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <SectionTitle title="My resumes" subtitle="PDF only, max 5 MB. Files are private; scanned images are not supported (no OCR)." />
          <input ref={fileRef} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(e) => upload(e.target.files?.[0])} />
          <button className="btn-primary mb-4 w-full" disabled={busy} onClick={() => fileRef.current?.click()}><Upload className="h-4 w-4" />Upload PDF</button>
          <Async state={resumes}>{(rows) => rows.length === 0 ? <EmptyState title="No resume uploaded" /> : (
            <ul className="space-y-2">{rows.map((r) => (
              <li key={r.id} className={`flex items-center justify-between gap-2 rounded-lg border p-3 ${selected?.id === r.id ? "border-brand-500" : "border-slate-200 dark:border-slate-700/60"}`}>
                <button className="flex min-w-0 items-center gap-2 text-left" onClick={() => pick(r)}><FileText className="h-4 w-4 shrink-0 text-brand-500" /><div className="min-w-0"><p className="truncate text-sm font-medium">{r.filename}</p><p className="text-xs text-slate-500">{shortDate(r.uploaded_at)} · {r.pages} page(s){r.extraction_status !== "OK" ? " · no text" : r.latest_overall !== null ? ` · score ${r.latest_overall.toFixed(0)}` : ""}</p></div></button>
                <button className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => remove(r)} aria-label={`Delete ${r.filename}`}><Trash2 className="h-4 w-4" /></button>
              </li>))}</ul>)}</Async>
        </Card>
        <Card className="lg:col-span-2">
          {!selected ? <EmptyState title="Select or upload a resume" /> : selected.extraction_status !== "OK" ? <p className="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">{selected.extraction_message}</p> : (
            <>
              <div className="mb-4 flex flex-wrap items-end gap-3">
                <label className="block flex-1"><span className="label">Compare with a company role (optional)</span>
                  <select className="input" value={company} onChange={(e) => setCompany(Number(e.target.value))}><option value={0}>General analysis</option>{companies.data?.map((c) => <option key={c.id} value={c.id}>{c.name} - {c.role}</option>)}</select></label>
                <button className="btn-primary" disabled={busy} onClick={run}>Analyse</button>
              </div>
              {analysis ? <Analysis a={analysis} onLlm={llm} /> : <EmptyState title="No analysis yet" hint="Click Analyse." />}
            </>
          )}
        </Card>
      </div>
    </>
  );
}
