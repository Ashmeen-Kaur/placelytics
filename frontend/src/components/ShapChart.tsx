import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Explanation } from "../types";
import { Badge } from "./ui";

/** Horizontal bar chart of per-feature contributions (SHAP values, or the labelled fallback). */
export function ShapChart({ explanation, top = 10 }: { explanation: Explanation; top?: number }) {
  const rows = explanation.contributions.slice(0, top).map((c) => ({
    name: c.label, value: Number(c.contribution.toFixed(4)), raw: c.value, direction: c.direction,
  }));
  const positives = explanation.contributions.filter((c) => c.direction === "positive").slice(0, 3);
  const negatives = explanation.contributions.filter((c) => c.direction === "negative").slice(0, 3);
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
        <Badge tone={explanation.is_shap ? "blue" : "amber"}>{explanation.is_shap ? `SHAP · ${explanation.method.replace("shap_", "")}` : "Occlusion fallback (not SHAP)"}</Badge>
        <span className="text-slate-500">units: {explanation.unit}</span>
      </div>
      {explanation.note && <p className="mb-3 rounded-md bg-amber-50 p-2 text-xs text-amber-700 dark:bg-amber-500/10 dark:text-amber-300">{explanation.note}</p>}
      <div style={{ height: Math.max(220, rows.length * 30) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ left: 10, right: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" horizontal={false} />
            <XAxis type="number" tick={{ fontSize: 11 }} />
            <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 11 }} />
            <Tooltip formatter={(v: unknown) => [Number(v).toFixed(4), "Contribution"]} labelFormatter={(l) => String(l)} />
            <ReferenceLine x={0} stroke="#64748b" />
            <Bar dataKey="value" radius={3}>
              {rows.map((r, i) => <Cell key={i} fill={r.value >= 0 ? "#10b981" : "#ef4444"} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <p className="mb-1 text-xs font-semibold uppercase text-emerald-600">Pushing probability up</p>
          {positives.length ? positives.map((c) => <p key={c.feature}>{c.label}: <span className="text-slate-500">{c.value === null ? "n/a" : c.value.toFixed(1)}</span> <span className="text-emerald-600">+{c.contribution.toFixed(3)}</span></p>) : <p className="text-slate-500">None</p>}
        </div>
        <div>
          <p className="mb-1 text-xs font-semibold uppercase text-rose-600">Pulling probability down</p>
          {negatives.length ? negatives.map((c) => <p key={c.feature}>{c.label}: <span className="text-slate-500">{c.value === null ? "n/a" : c.value.toFixed(1)}</span> <span className="text-rose-600">{c.contribution.toFixed(3)}</span></p>) : <p className="text-slate-500">None</p>}
        </div>
      </div>
    </div>
  );
}
