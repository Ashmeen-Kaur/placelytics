import { PlayCircle, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { Async, Badge, Card, PageHeader, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { modelApi } from "../../services";
import type { ModelVersionRec } from "../../types";
import { shortDate } from "../../utils/format";
import type { Tone } from "../../utils/format";

const TONE: Record<string, Tone> = { active: "green", candidate: "blue", archived: "slate", failed: "red", training: "amber" };
const DRIFT: Record<string, Tone> = { stable: "green", moderate: "amber", significant: "red", insufficient_data: "slate", unknown: "slate", ok: "green", attention: "amber" };

export default function Models() {
  const models = useAsync(() => modelApi.list(), []);
  const mon = useAsync(() => modelApi.monitoring(), []);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const training = (models.data ?? []).some((m) => m.status === "training");

  useEffect(() => {
    if (!training) return;
    const t = setInterval(() => models.reload(), 4000);
    return () => clearInterval(t);
  }, [training, models]);

  async function train() { setBusy(true); setMsg(null); try { await modelApi.train(); setMsg({ ok: true, text: "Training started. The result appears below as a candidate; it does not change the active model." }); models.reload(); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); } }
  async function activate(m: ModelVersionRec) {
    if (!window.confirm(`Activate ${m.version}? ${m.status === "archived" ? "This is a rollback to an older version." : ""}`)) return;
    setBusy(true); setMsg(null);
    try { await modelApi.activate(m.id); setMsg({ ok: true, text: `Activated ${m.version}.` }); models.reload(); mon.reload(); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); }
  }

  return (
    <>
      <PageHeader title="Model management" subtitle="Versioned models, controlled training, validated activation and monitoring."
        action={<button className="btn-primary" onClick={train} disabled={busy || training}><PlayCircle className="h-4 w-4" />{training ? "Training…" : "Train new model"}</button>} />
      <p className="mb-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">All metrics here come from SYNTHETIC DEMO DATA. They demonstrate the pipeline; they are not evidence of real-world placement prediction accuracy.</p>
      {msg && <p className={`mb-4 rounded-lg p-3 text-sm ${msg.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`} role="alert">{msg.text}</p>}
      <Card className="mb-6 overflow-x-auto">
        <SectionTitle title="Model versions" subtitle="Activation validates the artifact and metrics first; a failed training or activation never replaces the active model." />
        <Async state={models}>{(rows) => (
          <table className="w-full"><thead><tr><th className="th">Version</th><th className="th">Status</th><th className="th">Trained</th><th className="th text-right">Val AUC</th><th className="th text-right">Test AUC</th><th className="th text-right">Test acc.</th><th className="th text-right">Baseline acc.</th><th className="th">Dataset</th><th className="th" /></tr></thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{rows.map((m) => (
              <tr key={m.id}>
                <td className="td font-medium">{m.version}<p className="text-xs font-normal text-slate-500">{m.algorithm}</p>{m.error && <p className="text-xs text-rose-600">{m.error}</p>}</td>
                <td className="td"><Badge tone={TONE[m.status] ?? "slate"}>{m.status}</Badge></td><td className="td text-xs">{shortDate(m.trained_at)}</td>
                <td className="td text-right">{m.metrics?.validation_roc_auc?.toFixed(3) ?? "—"}</td><td className="td text-right">{m.metrics?.test?.roc_auc.toFixed(3) ?? "—"}</td><td className="td text-right">{m.metrics?.test?.accuracy.toFixed(3) ?? "—"}</td><td className="td text-right">{m.metrics?.baseline_test?.accuracy.toFixed(3) ?? "—"}</td>
                <td className="td text-xs text-slate-500">{m.dataset_fingerprint || "—"}</td>
                <td className="td text-right">{(m.status === "candidate" || m.status === "archived") && <button className="btn-ghost !py-1" disabled={busy} onClick={() => activate(m)}>{m.status === "archived" ? <><RotateCcw className="h-3.5 w-3.5" />Roll back</> : "Activate"}</button>}</td>
              </tr>))}</tbody></table>)}</Async>
      </Card>
      <Card>
        <SectionTitle title="Monitoring" subtitle="Practical checks, not proof of failure. Thresholds are documented defaults." />
        <Async state={mon}>{(r) => r.status === "no_model" ? <p className="text-sm text-rose-600">{r.message}</p> : (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap items-center gap-3"><Badge tone={DRIFT[r.overall_status ?? "unknown"] ?? "slate"}>Overall: {r.overall_status}</Badge><span className="text-slate-500">Active {r.active_version} · last trained {shortDate(r.last_trained)} · {r.current_rows} current students monitored</span></div>
            <div className="grid gap-4 md:grid-cols-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-ink-700"><p className="label">Input quality</p><Badge tone={DRIFT[r.input_quality?.status ?? "unknown"] ?? "slate"}>{r.input_quality?.status}</Badge>{r.input_quality?.issues.slice(0, 4).map((i, k) => <p key={k} className="mt-1 text-xs">{i.feature}: {i.issue} ({i.count})</p>)}</div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-ink-700"><p className="label">Prediction drift (PSI)</p><Badge tone={DRIFT[r.prediction_drift?.status ?? "unknown"] ?? "slate"}>{r.prediction_drift?.status}</Badge><p className="mt-1 text-xs">{r.prediction_drift?.psi ?? r.prediction_drift?.message}</p></div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-ink-700"><p className="label">Ground-truth performance</p><Badge tone={DRIFT[r.ground_truth_performance?.status ?? "unknown"] ?? "slate"}>{r.ground_truth_performance?.status}</Badge><p className="mt-1 text-xs">{r.ground_truth_performance?.roc_auc !== undefined ? `AUC ${r.ground_truth_performance.roc_auc} · acc ${r.ground_truth_performance.accuracy} (n=${r.ground_truth_performance.n})` : r.ground_truth_performance?.message}</p><p className="mt-1 text-[11px] text-amber-700">{r.ground_truth_performance?.caveat}</p></div>
            </div>
            <div><p className="label">Feature drift (largest PSI first) - {r.feature_drift?.status}</p>
              {r.feature_drift?.features.length ? <table className="w-full"><thead><tr><th className="th">Feature</th><th className="th text-right">PSI</th><th className="th">Status</th><th className="th text-right">Ref. mean</th><th className="th text-right">Current mean</th></tr></thead><tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{r.feature_drift.features.slice(0, 8).map((f) => <tr key={f.feature}><td className="td">{f.feature}</td><td className="td text-right">{f.psi}</td><td className="td"><Badge tone={DRIFT[f.psi_status] ?? "slate"}>{f.psi_status}</Badge></td><td className="td text-right">{f.reference_mean}</td><td className="td text-right">{f.current_mean}</td></tr>)}</tbody></table> : <p className="text-xs text-slate-500">{r.feature_drift?.message ?? "No drift statistics available."}</p>}</div>
            <p className="text-xs text-slate-500">Thresholds: PSI {r.thresholds?.psi_moderate} moderate / {r.thresholds?.psi_significant} significant; minimum {r.thresholds?.min_rows} rows. {r.note}</p>
          </div>)}</Async>
      </Card>
    </>
  );
}
