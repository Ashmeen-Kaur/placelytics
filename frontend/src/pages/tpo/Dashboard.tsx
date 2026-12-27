import { Download, GraduationCap, Percent, TrendingUp, Users, AlertTriangle, BadgeCheck } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Async, Card, EmptyState, PageHeader, SectionTitle, StatCard } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { analyticsApi, dataApi } from "../../services";
import { num } from "../../utils/format";

const BAND_COLORS: Record<string, string> = { "Placement Ready": "#10b981", Developing: "#f59e0b", "Needs Support": "#ef4444" };

export default function TpoDashboard() {
  const [dept, setDept] = useState("");
  const [batch, setBatch] = useState<number | "">("");
  const filters = useAsync(() => analyticsApi.filters(), []);
  const overview = useAsync(() => analyticsApi.overview(dept || undefined, batch), [dept, batch]);
  const depts = useAsync(() => analyticsApi.departments(batch), [batch]);
  const gaps = useAsync(() => analyticsApi.skillGaps(dept || undefined, batch), [dept, batch]);

  return (
    <>
      <PageHeader title="Placement analytics" subtitle="Live aggregates from the placement database."
        action={
          <div className="flex gap-2">
            <select className="input !w-44" value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Department filter"><option value="">All departments</option>{filters.data?.departments.map((d) => <option key={d}>{d}</option>)}</select>
            <select className="input !w-32" value={batch} onChange={(e) => setBatch(e.target.value ? Number(e.target.value) : "")} aria-label="Batch filter"><option value="">All batches</option>{filters.data?.batches.map((b) => <option key={b}>{b}</option>)}</select>
          </div>
        } />
      <Async state={overview}>
        {(o) => (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Total students" value={o.total_students} icon={<Users className="h-5 w-5" />} hint={`${o.current_students} current · ${o.historical_students} historical`} />
              <StatCard label="Average readiness" value={num(o.avg_readiness, 1)} icon={<TrendingUp className="h-5 w-5" />} hint={`Average CGPA ${num(o.avg_cgpa, 2)}`} />
              <StatCard label="Placement rate" value={o.placement_rate === null ? "—" : `${o.placement_rate}%`} icon={<Percent className="h-5 w-5" />} hint={`${o.placed_count} placed (historical batches) · avg ${num(o.avg_package_lpa, 1)} LPA`} />
              <StatCard label="Readiness ≥ threshold" value={o.above_ready_threshold} icon={<BadgeCheck className="h-5 w-5" />} hint={`Score ≥ ${o.ready_threshold}`} />
              <StatCard label="Needs support" value={o.below_at_risk_threshold} icon={<AlertTriangle className="h-5 w-5" />} tone="text-rose-600 dark:text-rose-400" hint={`Score < ${o.at_risk_threshold}`} />
            </div>

            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <SectionTitle title="Readiness distribution" subtitle="Number of students per 10-point score range (latest snapshot)" />
                <div style={{ height: 260 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={o.distribution} margin={{ left: -15 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" vertical={false} />
                      <XAxis dataKey="range" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} /><Tooltip />
                      <Bar dataKey="count" name="Students" radius={[4, 4, 0, 0]}>{o.distribution.map((d) => <Cell key={d.range} fill={d.from >= o.ready_threshold ? "#10b981" : d.from >= o.at_risk_threshold ? "#f59e0b" : "#ef4444"} />)}</Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
              <Card>
                <SectionTitle title="Readiness bands" />
                <div style={{ height: 260 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={o.bands} dataKey="count" nameKey="band" innerRadius={55} outerRadius={85} paddingAngle={3}>{o.bands.map((b) => <Cell key={b.band} fill={BAND_COLORS[b.band]} />)}</Pie>
                      <Tooltip /><Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <SectionTitle title="Department comparison" subtitle="Average readiness and historical placement rate" />
                <Async state={depts}>
                  {(rows) => rows.length === 0 ? <EmptyState title="No department data" /> : (
                    <div style={{ height: 320 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={rows.map((r) => ({ ...r, placement_rate: r.placement_rate ?? 0, avg_readiness: r.avg_readiness ?? 0 }))} margin={{ left: -15 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" vertical={false} />
                          <XAxis dataKey="department" tick={{ fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={60} /><YAxis domain={[0, 100]} tick={{ fontSize: 11 }} /><Tooltip /><Legend />
                          <Bar dataKey="avg_readiness" name="Avg readiness" fill="#06b6d4" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="placement_rate" name="Placement rate %" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </Async>
              </Card>
              <Card>
                <SectionTitle title="Skill-gap analytics" subtitle="Skills with the largest average gap to target" action={<button className="btn-ghost !py-1" onClick={() => dataApi.exportGaps(dept || undefined).catch((e) => window.alert((e as Error).message))}><Download className="h-3.5 w-3.5" />CSV</button>} />
                <Async state={gaps}>
                  {(rows) => rows.length === 0 ? <EmptyState title="No skill data" /> : (
                    <div style={{ height: 320 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={rows} layout="vertical" margin={{ left: 30 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" horizontal={false} />
                          <XAxis type="number" tick={{ fontSize: 11 }} /><YAxis type="category" dataKey="skill" width={110} tick={{ fontSize: 11 }} /><Tooltip />
                          <Bar dataKey="avg_gap" name="Avg gap (pts)" fill="#f59e0b" radius={[0, 4, 4, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </Async>
              </Card>
            </div>

            <Card className="overflow-x-auto">
              <SectionTitle title="Department table" />
              <Async state={depts}>
                {(rows) => (
                  <table className="w-full">
                    <thead><tr><th className="th">Department</th><th className="th text-right">Students</th><th className="th text-right">Avg CGPA</th><th className="th text-right">Avg readiness</th><th className="th text-right">Placement rate</th></tr></thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
                      {rows.map((r) => <tr key={r.department}><td className="td font-medium">{r.department}</td><td className="td text-right">{r.students}</td><td className="td text-right">{num(r.avg_cgpa, 2)}</td><td className="td text-right">{num(r.avg_readiness, 1)}</td><td className="td text-right">{r.placement_rate === null ? "—" : `${r.placement_rate}%`}</td></tr>)}
                    </tbody>
                  </table>
                )}
              </Async>
            </Card>
            <p className="flex items-center gap-2 text-xs text-slate-500"><GraduationCap className="h-4 w-4" />Placement rate uses historical batches only; readiness reflects each student's latest stored snapshot.</p>
          </div>
        )}
      </Async>
    </>
  );
}
