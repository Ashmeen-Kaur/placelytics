import { Award, Plus, Trash2 } from "lucide-react";
import { FormEvent, useState } from "react";
import { Async, Badge, Card, EmptyState, Field, Modal, PageHeader, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { certificationApi, projectApi } from "../../services";
import { shortDate } from "../../utils/format";

export default function StudentProjects() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const projects = useAsync(() => projectApi.list(sid), [sid]);
  const certs = useAsync(() => certificationApi.list(sid), [sid]);
  const [modal, setModal] = useState<"project" | "cert" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [p, setP] = useState({ title: "", description: "", technology_stack: "" });
  const [c, setC] = useState({ name: "", issuer: "", issue_date: "" });
  if (!sid) return <EmptyState title="No student profile is linked to this account" />;

  async function addProject(e: FormEvent) {
    e.preventDefault(); setError(null);
    try { await projectApi.create(p); setModal(null); setP({ title: "", description: "", technology_stack: "" }); projects.reload(); } catch (err) { setError((err as Error).message); }
  }
  async function addCert(e: FormEvent) {
    e.preventDefault(); setError(null);
    try { await certificationApi.create({ name: c.name, issuer: c.issuer, issue_date: c.issue_date || null }); setModal(null); setC({ name: "", issuer: "", issue_date: "" }); certs.reload(); } catch (err) { setError((err as Error).message); }
  }
  async function delProject(id: number) { try { await projectApi.remove(id); projects.reload(); } catch (err) { setError((err as Error).message); } }
  async function delCert(id: number) { try { await certificationApi.remove(id); certs.reload(); } catch (err) { setError((err as Error).message); } }

  return (
    <>
      <PageHeader title="Projects & certifications" subtitle="Evidence of applied skills. Project quality is graded by faculty (new projects start at a provisional score)." />
      {error && <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300" role="alert">{error}</p>}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Projects" action={<button className="btn-primary" onClick={() => { setModal("project"); setError(null); }}><Plus className="h-4 w-4" />Add</button>} />
          <Async state={projects}>
            {(rows) => rows.length === 0 ? <EmptyState title="No projects yet" hint="Add a project to strengthen your profile." /> : (
              <ul className="space-y-3">
                {rows.map((x) => (
                  <li key={x.id} className="rounded-lg border border-slate-200 p-3 dark:border-slate-700/60">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0"><p className="font-medium">{x.title}</p><p className="text-xs text-slate-500">{x.technology_stack}</p></div>
                      <div className="flex items-center gap-2"><Badge tone={x.quality_score >= 70 ? "green" : x.quality_score >= 50 ? "amber" : "slate"}>Quality {x.quality_score.toFixed(0)}</Badge>
                        <button className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => delProject(x.id)} aria-label={`Delete ${x.title}`}><Trash2 className="h-4 w-4" /></button></div>
                    </div>
                    {x.description && <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{x.description}</p>}
                  </li>
                ))}
              </ul>
            )}
          </Async>
        </Card>
        <Card>
          <SectionTitle title="Certifications" action={<button className="btn-primary" onClick={() => { setModal("cert"); setError(null); }}><Plus className="h-4 w-4" />Add</button>} />
          <Async state={certs}>
            {(rows) => rows.length === 0 ? <EmptyState title="No certifications yet" /> : (
              <ul className="divide-y divide-slate-200 dark:divide-slate-700/60">
                {rows.map((x) => (
                  <li key={x.id} className="flex items-center justify-between gap-3 py-3">
                    <div className="flex items-center gap-3"><Award className="h-4 w-4 text-brand-500" /><div><p className="text-sm font-medium">{x.name}</p><p className="text-xs text-slate-500">{x.issuer} · {shortDate(x.issue_date)}</p></div></div>
                    <button className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => delCert(x.id)} aria-label={`Delete ${x.name}`}><Trash2 className="h-4 w-4" /></button>
                  </li>
                ))}
              </ul>
            )}
          </Async>
        </Card>
      </div>
      {modal === "project" && (
        <Modal title="Add project" onClose={() => setModal(null)}>
          <form onSubmit={addProject} className="space-y-4">
            <Field label="Title"><input className="input" required minLength={2} value={p.title} onChange={(e) => setP({ ...p, title: e.target.value })} /></Field>
            <Field label="Technology stack"><input className="input" value={p.technology_stack} onChange={(e) => setP({ ...p, technology_stack: e.target.value })} placeholder="React, FastAPI, PostgreSQL" /></Field>
            <Field label="Description"><textarea className="input" rows={3} value={p.description} onChange={(e) => setP({ ...p, description: e.target.value })} /></Field>
            {error && <p className="text-sm text-rose-600">{error}</p>}
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setModal(null)}>Cancel</button><button className="btn-primary">Save</button></div>
          </form>
        </Modal>
      )}
      {modal === "cert" && (
        <Modal title="Add certification" onClose={() => setModal(null)}>
          <form onSubmit={addCert} className="space-y-4">
            <Field label="Name"><input className="input" required minLength={2} value={c.name} onChange={(e) => setC({ ...c, name: e.target.value })} /></Field>
            <Field label="Issuer"><input className="input" value={c.issuer} onChange={(e) => setC({ ...c, issuer: e.target.value })} /></Field>
            <Field label="Issue date"><input type="date" className="input" value={c.issue_date} onChange={(e) => setC({ ...c, issue_date: e.target.value })} /></Field>
            {error && <p className="text-sm text-rose-600">{error}</p>}
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setModal(null)}>Cancel</button><button className="btn-primary">Save</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}
