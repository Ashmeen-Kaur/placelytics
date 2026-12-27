import { RefreshCw } from "lucide-react";
import { useState } from "react";
import { Async, Badge, Card, EmptyState, PageHeader, ProgressBar } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { recommendationApi } from "../../services";
import type { Recommendation } from "../../types";
import type { Tone } from "../../utils/format";

const TONE: Record<string, Tone> = { High: "red", Medium: "amber", Low: "slate" };
const STATUS_TONE: Record<string, Tone> = { OPEN: "blue", IN_PROGRESS: "amber", COMPLETED: "green", DISMISSED: "slate", AUTO_RESOLVED: "green" };

function Item({ r, onStatus }: { r: Recommendation; onStatus: (id: number, s: string) => void }) {
  const closed = ["COMPLETED", "DISMISSED", "AUTO_RESOLVED"].includes(r.status);
  return (
    <li className={`rounded-xl border border-slate-200 p-4 dark:border-slate-700/60 ${closed ? "opacity-70" : ""}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2"><Badge tone={TONE[r.priority_label]}>{r.priority_label} · {r.priority.toFixed(0)}</Badge><Badge>{r.category}</Badge>{r.company && <Badge tone="blue">{r.company}</Badge>}<Badge tone={STATUS_TONE[r.status] ?? "slate"}>{r.status.replace("_", " ")}</Badge></div>
          <p className="mt-2 font-medium text-slate-900 dark:text-white">{r.title}</p>
        </div>
        {!closed && (
          <div className="flex gap-2">
            {r.status === "OPEN" && <button className="btn-ghost !py-1" onClick={() => onStatus(r.id, "IN_PROGRESS")}>Start</button>}
            <button className="btn-primary !py-1" onClick={() => onStatus(r.id, "COMPLETED")}>Mark done</button>
            <button className="btn-ghost !py-1" onClick={() => onStatus(r.id, "DISMISSED")}>Dismiss</button>
          </div>
        )}
      </div>
      <p className="mt-2 text-sm text-slate-600 dark:text-slate-300"><b>Why:</b> {r.rationale}</p>
      <p className="mt-1 text-sm text-slate-600 dark:text-slate-300"><b>Action:</b> {r.action}</p>
      {r.current_value !== null && r.target_value !== null && r.category !== "PROJECT" && (
        <div className="mt-3"><div className="mb-1 flex justify-between text-xs text-slate-500"><span>Current {r.current_value.toFixed(0)} → target {r.target_value.toFixed(0)}{r.gap > 0 ? ` · gap ${r.gap.toFixed(0)}` : ""}</span>
          {r.progress_change !== null && r.progress_change !== 0 && <span className={r.progress_change > 0 ? "text-emerald-600" : "text-rose-600"}>{r.progress_change > 0 ? "+" : ""}{r.progress_change.toFixed(1)} since generated</span>}</div>
          <ProgressBar value={r.current_value} max={Math.max(r.target_value, 1)} color={r.gap > 0 ? "#f59e0b" : "#10b981"} /></div>
      )}
    </li>
  );
}

export default function Recommendations() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const state = useAsync(() => recommendationApi.list(sid), [sid]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [filter, setFilter] = useState<"active" | "all">("active");
  if (!sid) return <EmptyState title="No student profile is linked to this account" />;

  async function regenerate() { setBusy(true); setErr(null); try { await recommendationApi.generate(sid); state.reload(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } }
  async function status(id: number, s: string) { setErr(null); try { await recommendationApi.setStatus(id, s); state.reload(); } catch (e) { setErr((e as Error).message); } }

  return (
    <>
      <PageHeader title="Recommendations" subtitle="Generated from your own skills, assessments, projects and matched companies."
        action={<button className="btn-primary" onClick={regenerate} disabled={busy}><RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} />Refresh from latest data</button>} />
      {err && <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700" role="alert">{err}</p>}
      <Async state={state}>
        {(d) => {
          const items = d.items.filter((r) => filter === "all" || ["OPEN", "IN_PROGRESS"].includes(r.status));
          return (
            <div className="space-y-4">
              <Card className="flex flex-wrap items-center gap-6">
                <div><p className="label">Skill-gap score</p><p className="text-2xl font-semibold">{d.summary.skill_gap_score ?? "—"}<span className="text-sm text-slate-500"> / 100 (lower is better)</span></p></div>
                <div><p className="label">Skills improved since generated</p><p className="text-2xl font-semibold">{d.summary.skills_improved_since_generated}</p></div>
                <div className="flex flex-wrap gap-2">{Object.entries(d.summary.by_status).map(([k, v]) => <Badge key={k} tone={STATUS_TONE[k] ?? "slate"}>{k.replace("_", " ")} {v}</Badge>)}</div>
                <div className="ml-auto flex gap-2"><button className={filter === "active" ? "btn-primary !py-1" : "btn-ghost !py-1"} onClick={() => setFilter("active")}>Active</button><button className={filter === "all" ? "btn-primary !py-1" : "btn-ghost !py-1"} onClick={() => setFilter("all")}>All</button></div>
              </Card>
              <p className="text-xs text-slate-500">{d.summary.note} Priority orders this list only; it is not a score of your ability.</p>
              {items.length === 0 ? <Card><EmptyState title="Nothing to do right now" hint="Take new assessments or update your skills, then refresh." /></Card> : <ul className="space-y-3">{items.map((r) => <Item key={r.id} r={r} onStatus={status} />)}</ul>}
            </div>
          );
        }}
      </Async>
    </>
  );
}
