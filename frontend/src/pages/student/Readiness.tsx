import { RefreshCw } from "lucide-react";
import { useState } from "react";
import { PolarAngleAxis, PolarGrid, Radar, RadarChart, ResponsiveContainer } from "recharts";
import { CompanyFitList } from "../../components/CompanyFitList";
import { DimensionBars } from "../../components/DimensionBars";
import { HistoryChart } from "../../components/HistoryChart";
import { ScoreGauge } from "../../components/ScoreGauge";
import { ShapChart } from "../../components/ShapChart";
import { Async, Badge, Card, EmptyState, PageHeader, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { readinessApi } from "../../services";
import { bandTone, labelTone, pct, shortDate } from "../../utils/format";

export default function StudentReadiness() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const det = useAsync(() => readinessApi.get(sid), [sid]);
  const method = useAsync(() => readinessApi.methodology(), []);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  if (!sid) return <EmptyState title="No student profile is linked to this account" />;

  async function snapshot() {
    setBusy(true); setMsg(null);
    try { const d = await readinessApi.snapshot(sid); setMsg(`Snapshot #${d.saved_snapshot_id} stored with model ${d.prediction.model_version}.`); det.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  }

  return (
    <>
      <PageHeader title="Readiness" subtitle="How your score is built, what the model thinks, and how you are trending."
        action={<button className="btn-primary" onClick={snapshot} disabled={busy}><RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} />Recalculate & save snapshot</button>} />
      {msg && <p className="mb-4 rounded-lg bg-brand-50 p-3 text-sm text-brand-800 dark:bg-brand-500/10 dark:text-brand-200">{msg}</p>}
      <Async state={det}>
        {(d) => (
          <div className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="flex flex-col items-center gap-3 text-center">
                <ScoreGauge score={d.readiness.score} size={160} label="of 100" />
                <Badge tone={bandTone(d.readiness.band)}>{d.readiness.band}</Badge>
                <div className="text-sm text-slate-500">ML placement probability</div>
                <div className="text-3xl font-semibold">{pct(d.prediction.probability, 0)}</div>
                <Badge tone={labelTone(d.prediction.label)}>{d.prediction.label ?? "Unavailable"}</Badge>
                <p className="text-[11px] text-slate-500">Model {d.prediction.model_version ?? "n/a"} · computed {shortDate(d.computed_at)}</p>
              </Card>
              <Card className="lg:col-span-2">
                <SectionTitle title="Dimension profile" subtitle="Each dimension is scored 0-100, then weighted into the readiness score" />
                <div className="grid items-center gap-4 md:grid-cols-2">
                  <div style={{ height: 260 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <RadarChart data={d.readiness.dimensions.map((x) => ({ name: x.label, value: x.value }))}>
                        <PolarGrid />
                        <PolarAngleAxis dataKey="name" tick={{ fontSize: 9 }} />
                        <Radar dataKey="value" stroke="#06b6d4" fill="#06b6d4" fillOpacity={0.35} />
                      </RadarChart>
                    </ResponsiveContainer>
                  </div>
                  <DimensionBars dimensions={d.readiness.dimensions} />
                </div>
              </Card>
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card><SectionTitle title="Why this prediction?" subtitle="Feature contributions for your profile" />{d.explanation ? <ShapChart explanation={d.explanation} /> : <EmptyState title="Explanation unavailable" hint={d.prediction.message ?? undefined} />}</Card>
              <Card><SectionTitle title="Readiness history" subtitle="Each point is a stored snapshot with model version and feature values" /><HistoryChart history={d.history} /></Card>
            </div>
            <Card><SectionTitle title="Company fit" subtitle="Rule-based eligibility and match against each company" /><CompanyFitList studentId={sid} /></Card>
            <Card>
              <SectionTitle title="Methodology" subtitle={method.data?.note} />
              <Async state={method}>
                {(m) => (
                  <table className="w-full">
                    <thead><tr><th className="th">Dimension</th><th className="th">Weight</th><th className="th">Definition</th></tr></thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
                      {Object.entries(m.weights).map(([k, w]) => <tr key={k}><td className="td font-medium">{k.replace(/_/g, " ")}</td><td className="td">{w}%</td><td className="td text-slate-500">{m.descriptions[k]}</td></tr>)}
                    </tbody>
                  </table>
                )}
              </Async>
            </Card>
          </div>
        )}
      </Async>
    </>
  );
}
