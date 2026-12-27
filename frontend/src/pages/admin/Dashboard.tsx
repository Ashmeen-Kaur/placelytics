import { Building2, Cpu, Database, Plus, Trash2, Users } from "lucide-react";
import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Async, Badge, Card, Field, Modal, PageHeader, SectionTitle, StatCard } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { analyticsApi, mlApi, userApi } from "../../services";
import type { ModelInfo } from "../../types";
import { shortDate } from "../../utils/format";

function ModelCard({ info }: { info: ModelInfo }) {
  const names = Object.keys(info.models);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Badge tone="green">Selected: {info.selected_model.replace(/_/g, " ")}</Badge><span className="text-slate-500">version {info.model_version} · trained {shortDate(info.trained_at)}</span>
      </div>
      <p className="text-xs text-slate-500">Selection rule: {info.selection_criterion}. Explainability: {info.explainability}. Dataset: {info.dataset.rows} rows ({info.dataset.label}); train/val/test = {info.dataset.train}/{info.dataset.validation}/{info.dataset.test}.</p>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead><tr><th className="th">Model</th><th className="th text-right">Val AUC</th><th className="th text-right">Test acc.</th><th className="th text-right">Test prec.</th><th className="th text-right">Test recall</th><th className="th text-right">Test F1</th><th className="th text-right">Test AUC</th><th className="th text-right">CV AUC</th><th className="th">Confusion (test)</th></tr></thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
            {names.map((n) => {
              const m = info.models[n]; const t = m.test; const cm = t.confusion_matrix;
              return (
                <tr key={n} className={n === info.selected_model ? "bg-brand-50/60 dark:bg-brand-500/10" : ""}>
                  <td className="td font-medium">{n.replace(/_/g, " ")}</td><td className="td text-right">{m.validation.roc_auc.toFixed(3)}</td><td className="td text-right">{t.accuracy.toFixed(3)}</td>
                  <td className="td text-right">{t.precision.toFixed(3)}</td><td className="td text-right">{t.recall.toFixed(3)}</td><td className="td text-right">{t.f1.toFixed(3)}</td><td className="td text-right">{t.roc_auc.toFixed(3)}</td><td className="td text-right">{m.cv_roc_auc_mean.toFixed(3)}</td>
                  <td className="td text-xs text-slate-500">TN {cm.tn} · FP {cm.fp} · FN {cm.fn} · TP {cm.tp}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div>
        <p className="label">Top features (permutation importance, validation set)</p>
        <div className="flex flex-wrap gap-2">{info.feature_importance_permutation_validation.slice(0, 8).map((f) => <Badge key={f.feature} tone="blue">{f.label} · {f.importance.toFixed(3)}</Badge>)}</div>
      </div>
      <p className="text-xs text-slate-500">Excluded to prevent leakage: {info.leakage_excluded_columns.join(", ")}.</p>
    </div>
  );
}

export default function AdminDashboard() {
  const { user } = useAuth();
  const counts = useAsync(() => analyticsApi.system(), []);
  const info = useAsync(() => mlApi.info(), []);
  const users = useAsync(() => userApi.list(), []);
  const [open, setOpen] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [f, setF] = useState({ name: "", email: "", password: "", role: "TPO" });

  async function create(e: FormEvent) {
    e.preventDefault(); setErr(null);
    try { await userApi.create(f); setOpen(false); setF({ name: "", email: "", password: "", role: "TPO" }); users.reload(); counts.reload(); } catch (x) { setErr((x as Error).message); }
  }
  async function toggle(id: number, active: boolean) { setErr(null); try { await userApi.update(id, { is_active: !active }); users.reload(); } catch (x) { setErr((x as Error).message); } }
  async function remove(id: number) { if (!window.confirm("Delete this user?")) return; setErr(null); try { await userApi.remove(id); users.reload(); counts.reload(); } catch (x) { setErr((x as Error).message); } }

  return (
    <>
      <PageHeader title="System overview" subtitle="Administration: users, data inventory and model information." action={<div className="flex flex-wrap gap-2"><Link to="/tpo/companies" className="btn-ghost"><Building2 className="h-4 w-4" />Companies</Link><Link to="/admin/import" className="btn-ghost">Data import</Link><Link to="/admin/documents" className="btn-ghost">Documents</Link><Link to="/admin/models" className="btn-primary">Models & monitoring</Link></div>} />
      <div className="space-y-6">
        <Async state={counts}>
          {(c) => (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Users" value={c.users} icon={<Users className="h-5 w-5" />} hint={Object.entries(c.users_by_role).map(([r, n]) => `${r} ${n}`).join(" · ")} />
              <StatCard label="Students" value={c.students} icon={<Database className="h-5 w-5" />} hint={`${c.assessments} assessments · ${c.projects} projects`} />
              <StatCard label="Companies" value={c.companies} icon={<Building2 className="h-5 w-5" />} hint={`${c.placements} historical placements`} />
              <StatCard label="Audit snapshots" value={c.readiness_snapshots} icon={<Cpu className="h-5 w-5" />} hint={`${c.skills} skills in catalogue`} />
            </div>
          )}
        </Async>
        <Card><SectionTitle title="Model information" subtitle="Metrics are produced by the real training run (python -m ml.training.train)" /><Async state={info}>{(i) => <ModelCard info={i} />}</Async></Card>
        <Card className="overflow-x-auto">
          <SectionTitle title="User management" subtitle="Showing up to 1000 users" action={<button className="btn-primary" onClick={() => { setOpen(true); setErr(null); }}><Plus className="h-4 w-4" />New user</button>} />
          {err && <p className="mb-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-700" role="alert">{err}</p>}
          <Async state={users}>
            {(rows) => (
              <div className="max-h-96 overflow-y-auto">
                <table className="w-full">
                  <thead className="sticky top-0 bg-white dark:bg-ink-800"><tr><th className="th">Name</th><th className="th">Email</th><th className="th">Role</th><th className="th">Status</th><th className="th" /></tr></thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
                    {rows.map((u) => (
                      <tr key={u.id}><td className="td">{u.name}</td><td className="td text-slate-500">{u.email}</td><td className="td"><Badge tone={u.role === "ADMIN" ? "red" : u.role === "STUDENT" ? "slate" : "blue"}>{u.role}</Badge></td>
                        <td className="td"><button className="text-xs underline" disabled={u.id === user?.id} onClick={() => toggle(u.id, u.is_active)}>{u.is_active ? "Active — disable" : "Disabled — enable"}</button></td>
                        <td className="td text-right"><button disabled={u.id === user?.id} className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30" onClick={() => remove(u.id)} aria-label={`Delete ${u.email}`}><Trash2 className="h-4 w-4" /></button></td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Async>
        </Card>
      </div>
      {open && (
        <Modal title="Create user" onClose={() => setOpen(false)}>
          <form onSubmit={create} className="space-y-3">
            <Field label="Name"><input className="input" required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field label="Email"><input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
            <Field label="Password (min 8 characters)"><input className="input" type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
            <Field label="Role"><select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}><option>ADMIN</option><option>TPO</option><option>FACULTY</option><option>STUDENT</option></select></Field>
            {err && <p className="text-sm text-rose-600">{err}</p>}
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary">Create</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}
