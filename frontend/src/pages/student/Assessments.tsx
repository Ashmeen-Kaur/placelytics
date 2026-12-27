import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Async, Badge, Card, EmptyState, PageHeader, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { assessmentApi } from "../../services";
import type { Assessment } from "../../types";
import { shortDate } from "../../utils/format";

function Body({ rows }: { rows: Assessment[] }) {
  const [cat, setCat] = useState("");
  const cats = useMemo(() => Array.from(new Set(rows.map((r) => r.category))).sort(), [rows]);
  const summary = useMemo(() => cats.map((c) => {
    const xs = rows.filter((r) => r.category === c);
    return { category: c.replace(/_/g, " "), average: Number((xs.reduce((a, r) => a + r.percentage, 0) / xs.length).toFixed(1)), count: xs.length };
  }), [rows, cats]);
  const shown = rows.filter((r) => !cat || r.category === cat);
  return (
    <div className="space-y-6">
      <Card>
        <SectionTitle title="Average by category" subtitle="Mean percentage across all attempts" />
        <div style={{ height: 260 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={summary} margin={{ left: -15 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 10 }} interval={0} angle={-15} textAnchor="end" height={55} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="average" fill="#06b6d4" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <Card className="overflow-x-auto">
        <SectionTitle title="Assessment history" subtitle={`${shown.length} record(s). Scores are entered by faculty / placement cell.`}
          action={<select className="input !w-52" value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Filter by category"><option value="">All categories</option>{cats.map((c) => <option key={c} value={c}>{c.replace(/_/g, " ")}</option>)}</select>} />
        <table className="w-full">
          <thead><tr><th className="th">Date</th><th className="th">Category</th><th className="th">Type</th><th className="th text-right">Score</th><th className="th text-right">%</th></tr></thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
            {shown.map((a) => (
              <tr key={a.id}><td className="td">{shortDate(a.assessment_date)}</td><td className="td">{a.category.replace(/_/g, " ")}</td><td className="td text-slate-500">{a.assessment_type}</td>
                <td className="td text-right">{a.score} / {a.max_score}</td><td className="td text-right"><Badge tone={a.percentage >= 75 ? "green" : a.percentage >= 50 ? "amber" : "red"}>{a.percentage.toFixed(0)}%</Badge></td></tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

export default function StudentAssessments() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const state = useAsync(() => assessmentApi.list(sid), [sid]);
  if (!sid) return <EmptyState title="No student profile is linked to this account" />;
  return (
    <>
      <PageHeader title="Assessments" subtitle="Your recorded test, interview and communication results." />
      <Async state={state}>{(rows) => rows.length ? <Body rows={rows} /> : <EmptyState title="No assessments recorded yet" hint="Results appear here once faculty or the placement cell records them." />}</Async>
    </>
  );
}
