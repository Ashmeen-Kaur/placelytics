import { Plus, Trash2 } from "lucide-react";
import { FormEvent, useState } from "react";
import { Async, Badge, Card, EmptyState, Field, Modal, PageHeader, ProgressBar, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { skillApi } from "../../services";

export default function StudentSkills() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const skills = useAsync(() => skillApi.forStudent(sid), [sid]);
  const catalog = useAsync(() => skillApi.catalog(), []);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ skill_id: 0, proficiency: 50, target_level: 75 });

  if (!sid) return <EmptyState title="No student profile is linked to this account" />;

  async function save(skillId: number, proficiency: number, target: number) {
    setError(null);
    try { await skillApi.upsert(sid, skillId, { proficiency, target_level: target }); skills.reload(); } catch (e) { setError((e as Error).message); }
  }
  async function remove(skillId: number) {
    setError(null);
    try { await skillApi.remove(sid, skillId); skills.reload(); } catch (e) { setError((e as Error).message); }
  }
  async function add(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      if (!form.skill_id) throw new Error("Choose a skill");
      await skillApi.add(sid, form);
      setAdding(false);
      skills.reload();
    } catch (err) { setError((err as Error).message); }
  }

  return (
    <>
      <PageHeader title="Skills" subtitle="Self-assessed proficiency against target level. Gaps drive your readiness plan."
        action={<button className="btn-primary" onClick={() => { setAdding(true); setError(null); }}><Plus className="h-4 w-4" />Add skill</button>} />
      {error && <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300" role="alert">{error}</p>}
      <Card className="overflow-x-auto">
        <SectionTitle title="My skills" subtitle="Edit the sliders to update; changes recalculate your readiness." />
        <Async state={skills}>
          {(rows) => rows.length === 0 ? <EmptyState title="No skills yet" hint="Add your first skill to start tracking gaps." /> : (
            <table className="w-full">
              <thead><tr><th className="th">Skill</th><th className="th">Category</th><th className="th w-64">Proficiency</th><th className="th w-32">Target</th><th className="th">Gap</th><th className="th" /></tr></thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
                {rows.map((s) => (
                  <tr key={s.skill_id}>
                    <td className="td font-medium">{s.skill_name}</td>
                    <td className="td text-slate-500">{s.category}</td>
                    <td className="td">
                      <input type="range" min={0} max={100} defaultValue={s.proficiency} className="w-full accent-cyan-600" aria-label={`${s.skill_name} proficiency`}
                        onMouseUp={(e) => save(s.skill_id, Number((e.target as HTMLInputElement).value), s.target_level)} onTouchEnd={(e) => save(s.skill_id, Number((e.target as HTMLInputElement).value), s.target_level)}
                        onKeyUp={(e) => save(s.skill_id, Number((e.target as HTMLInputElement).value), s.target_level)} />
                      <ProgressBar value={s.proficiency} target={s.target_level} color={s.gap > 0 ? "#f59e0b" : "#10b981"} />
                    </td>
                    <td className="td"><input type="number" min={0} max={100} defaultValue={s.target_level} className="input !w-20" aria-label={`${s.skill_name} target`} onBlur={(e) => save(s.skill_id, s.proficiency, Number(e.target.value))} /></td>
                    <td className="td">{s.gap > 0 ? <Badge tone="amber">{s.gap.toFixed(0)}</Badge> : <Badge tone="green">On target</Badge>}</td>
                    <td className="td text-right"><button className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => remove(s.skill_id)} aria-label={`Remove ${s.skill_name}`}><Trash2 className="h-4 w-4" /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Async>
      </Card>
      {adding && (
        <Modal title="Add skill" onClose={() => setAdding(false)}>
          <form onSubmit={add} className="space-y-4">
            <Field label="Skill">
              <select className="input" value={form.skill_id} onChange={(e) => setForm({ ...form, skill_id: Number(e.target.value) })}>
                <option value={0}>Select…</option>
                {(catalog.data ?? []).filter((c) => !(skills.data ?? []).some((s) => s.skill_id === c.id)).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.category})</option>)}
              </select>
            </Field>
            <Field label={`Current proficiency: ${form.proficiency}`}><input type="range" min={0} max={100} className="w-full accent-cyan-600" value={form.proficiency} onChange={(e) => setForm({ ...form, proficiency: Number(e.target.value) })} /></Field>
            <Field label="Target level"><input type="number" min={0} max={100} className="input" value={form.target_level} onChange={(e) => setForm({ ...form, target_level: Number(e.target.value) })} /></Field>
            {error && <p className="text-sm text-rose-600">{error}</p>}
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setAdding(false)}>Cancel</button><button className="btn-primary">Add</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}
