import { CheckCircle2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Badge, Card, Field, PageHeader, SectionTitle } from "../../components/ui";
import { dataApi } from "../../services";
import type { ImportPreview } from "../../types";

const KINDS: { id: string; label: string; hint: string }[] = [
  { id: "students", label: "Students", hint: "student_id, name, department, batch, semester, cgpa [, resume_score, email]" },
  { id: "skills", label: "Skills", hint: "name, category" },
  { id: "assessments", label: "Assessments", hint: "student_id (must exist), assessment_type, category, score, max_score, assessment_date" },
  { id: "companies", label: "Companies", hint: "name, industry, role, minimum_cgpa [, required_skills|a|b, preferred_skills, description, minimum_readiness]" },
  { id: "outcomes", label: "Historical outcomes", hint: "student_id, company, role, package, placement_date (stored for reporting; not used to retrain automatically)" },
];

export default function DataImport() {
  const [kind, setKind] = useState("students");
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const ref = useRef<HTMLInputElement>(null);

  async function choose(file: File | undefined) {
    if (!file) return;
    setBusy(true); setMsg(null); setPreview(null);
    try { setPreview(await dataApi.preview(kind, file)); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); if (ref.current) ref.current.value = ""; }
  }
  async function commit() {
    if (!preview?.token) return;
    setBusy(true);
    try { const r = await dataApi.commit(preview.token); setMsg({ ok: true, text: `Imported ${r.imported} ${r.kind} row(s). ${r.note}` }); setPreview(null); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); }
  }
  const info = KINDS.find((k) => k.id === kind);

  return (
    <>
      <PageHeader title="Data import" subtitle="Validate a CSV first, review row-level errors, then confirm. Imports are all-or-nothing." />
      {msg && <p className={`mb-4 rounded-lg p-3 text-sm ${msg.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`} role="alert">{msg.text}</p>}
      <Card className="mb-6">
        <div className="grid gap-4 md:grid-cols-3">
          <Field label="Dataset type"><select className="input" value={kind} onChange={(e) => { setKind(e.target.value); setPreview(null); }}>{KINDS.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}</select></Field>
          <div className="md:col-span-2"><p className="label">Expected columns</p><p className="text-sm text-slate-600 dark:text-slate-300">{info?.hint}</p></div>
        </div>
        <input ref={ref} type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => choose(e.target.files?.[0])} />
        <button className="btn-primary mt-4" disabled={busy} onClick={() => ref.current?.click()}><Upload className="h-4 w-4" />Choose CSV and validate</button>
        <p className="mt-2 text-xs text-slate-500">Ready-made demo files are in <code>data/import_demo/</code> (see its README). Import in order: Students → Skills → Companies → Assessments → Historical outcomes.</p>
      </Card>
      {preview && (
        <Card>
          <SectionTitle title={`Validation result - ${preview.kind}`} />
          <div className="mb-4 flex flex-wrap gap-3"><Badge tone="blue">{preview.total_rows} rows</Badge><Badge tone="green">{preview.valid_count} valid</Badge><Badge tone={preview.error_count ? "red" : "slate"}>{preview.error_count} errors</Badge></div>
          {preview.missing_columns.length > 0 && <p className="mb-3 text-sm text-rose-600">Missing required columns: {preview.missing_columns.join(", ")}</p>}
          {preview.unknown_columns.length > 0 && <p className="mb-3 text-xs text-amber-700">Ignored columns: {preview.unknown_columns.join(", ")}</p>}
          {preview.errors.length > 0 && <div className="mb-4 max-h-64 overflow-y-auto"><table className="w-full"><thead><tr><th className="th">Row</th><th className="th">Field</th><th className="th">Problem</th></tr></thead><tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{preview.errors.map((e, i) => <tr key={i}><td className="td">{e.row}</td><td className="td">{e.field}</td><td className="td">{e.message}</td></tr>)}</tbody></table></div>}
          {preview.sample.length > 0 && <div className="mb-4"><p className="label">Sample of valid rows</p><pre className="overflow-x-auto rounded-lg bg-slate-50 p-3 text-xs dark:bg-ink-700">{JSON.stringify(preview.sample, null, 1)}</pre></div>}
          <p className="mb-3 text-xs text-slate-500">{preview.transaction_rule}</p>
          <button className="btn-primary" disabled={!preview.can_commit || busy} onClick={commit}><CheckCircle2 className="h-4 w-4" />{preview.can_commit ? `Confirm import of ${preview.valid_count} rows` : "Fix the errors and upload again"}</button>
        </Card>
      )}
    </>
  );
}
