import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Snapshot } from "../types";
import { shortDate } from "../utils/format";
import { EmptyState } from "./ui";

export function HistoryChart({ history }: { history: Snapshot[] }) {
  if (history.length < 1) return <EmptyState title="No readiness history yet" hint="Snapshots are stored whenever readiness is recalculated." />;
  const data = history.map((h) => ({ date: shortDate(h.created_at), Readiness: Number(h.readiness_score.toFixed(1)), "ML probability (%)": Number((h.prediction_probability * 100).toFixed(1)) }));
  return (
    <div style={{ height: 240 }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ left: -10, right: 10 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" />
          <XAxis dataKey="date" tick={{ fontSize: 11 }} />
          <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="Readiness" stroke="#06b6d4" strokeWidth={2.5} dot />
          <Line type="monotone" dataKey="ML probability (%)" stroke="#8b5cf6" strokeWidth={2} strokeDasharray="5 3" dot />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
