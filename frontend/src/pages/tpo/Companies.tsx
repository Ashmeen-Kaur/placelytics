import { Building2, Plus } from "lucide-react";
import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Async, Badge, Card, EmptyState, Field, Modal, PageHeader } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { companyApi } from "../../services";

const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

export default function Companies() {
  const { user } = useAuth();
  const canEdit = user?.role === "ADMIN" || user?.role === "TPO";
  const state = useAsync(() => companyApi.list(), []);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [f, setF] = useState({ name: "", industry: "", role: "", minimum_cgpa: 7, required: "", preferred: "", description: "" });

  async function create(e: FormEvent) {
    e.preventDefault(); setError(null);
    try {
      await companyApi.create({ name: f.name, industry: f.industry, role: f.role, minimum_cgpa: f.minimum_cgpa, required_skills: split(f.required), preferred_skills: split(f.preferred), description: f.description });
      setOpen(false); setF({ name: "", industry: "", role: "", minimum_cgpa: 7, required: "", preferred: "", description: "" }); state.reload();
    } catch (err) { setError((err as Error).message); }
  }

  return (
    <>
      <PageHeader title="Companies" subtitle="The college–company bridge: requirements, eligibility and matched students."
        action={canEdit ? <button className="btn-primary" onClick={() => { setOpen(true); setError(null); }}><Plus className="h-4 w-4" />Add company</button> : undefined} />
      <Async state={state}>
        {(rows) => rows.length === 0 ? <Card><EmptyState title="No companies yet" /></Card> : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {rows.map((c) => (
              <Link key={c.id} to={`/tpo/companies/${c.id}`} className="card block p-5 transition hover:border-brand-400 hover:shadow-lg">
                <div className="flex items-start gap-3">
                  <div className="rounded-lg bg-brand-50 p-2.5 text-brand-600 dark:bg-brand-500/10"><Building2 className="h-5 w-5" /></div>
                  <div className="min-w-0"><p className="truncate font-semibold text-slate-900 dark:text-white">{c.name}</p><p className="truncate text-xs text-slate-500">{c.industry}</p></div>
                </div>
                <p className="mt-3 text-sm font-medium">{c.role}</p>
                <p className="text-xs text-slate-500">Minimum CGPA {c.minimum_cgpa.toFixed(1)}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">{c.required_skills.map((s) => <Badge key={s} tone="blue">{s}</Badge>)}</div>
              </Link>
            ))}
          </div>
        )}
      </Async>
      {open && (
        <Modal title="Add company" onClose={() => setOpen(false)}>
          <form onSubmit={create} className="space-y-3">
            <Field label="Name"><input className="input" required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Industry"><input className="input" required minLength={2} value={f.industry} onChange={(e) => setF({ ...f, industry: e.target.value })} /></Field>
              <Field label="Role"><input className="input" required minLength={2} value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} /></Field>
            </div>
            <Field label="Minimum CGPA"><input type="number" step="0.1" min={0} max={10} className="input" value={f.minimum_cgpa} onChange={(e) => setF({ ...f, minimum_cgpa: Number(e.target.value) })} /></Field>
            <Field label="Required skills (comma separated, must match skill names)"><input className="input" value={f.required} onChange={(e) => setF({ ...f, required: e.target.value })} placeholder="Python, SQL" /></Field>
            <Field label="Preferred skills"><input className="input" value={f.preferred} onChange={(e) => setF({ ...f, preferred: e.target.value })} /></Field>
            <Field label="Description"><textarea className="input" rows={3} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
            {error && <p className="text-sm text-rose-600">{error}</p>}
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary">Create</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}
