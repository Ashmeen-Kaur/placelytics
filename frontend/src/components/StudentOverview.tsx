import { Award, FolderGit2, ShieldCheck, Sparkles, Target } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAsync } from "../hooks/useAsync";
import { readinessApi, studentApi } from "../services";
import type { ReadinessDetail, StudentFull } from "../types";
import { bandTone, labelTone, num, pct, scoreColor, shortDate } from "../utils/format";
import { DimensionBars } from "./DimensionBars";
import { HistoryChart } from "./HistoryChart";
import { ScoreGauge } from "./ScoreGauge";
import { ShapChart } from "./ShapChart";
import { SkillGaps } from "./SkillGaps";
import { Async, Badge, Card, EmptyState, ProgressBar, SectionTitle, StatCard } from "./ui";

const TECH = [["python_score", "Python"], ["dsa_score", "DSA"], ["sql_score", "SQL"], ["ml_score", "Machine Learning"]] as const;
const CATS = [
  ["python_score", "Python"], ["dsa_score", "DSA"], ["sql_score", "SQL"], ["ml_score", "ML"], ["aptitude_score", "Aptitude"],
  ["communication_score", "Comm."], ["technical_interview_score", "Tech Int."], ["mock_interview_score", "Mock Int."],
] as const;

function ScoreRow({ label, value }: { label: string; value: number | null | undefined }) {
  return (
    <div>
      <div className="mb-1 flex justify-between text-sm"><span>{label}</span><span className="font-medium">{value === null || value === undefined ? "No data" : value.toFixed(0)}</span></div>
      <ProgressBar value={value ?? 0} color={scoreColor(value ?? 0)} />
    </div>
  );
}

function Body({ full, det, detailed }: { full: StudentFull; det: ReadinessDetail; detailed: boolean }) {
  const f = det.features;
  const prob = det.prediction.probability;
  const avgProject = full.projects.length ? full.projects.reduce((a, p) => a + p.quality_score, 0) / full.projects.length : null;
  const chart = CATS.map(([k, name]) => ({ name, score: f[k] === null || f[k] === undefined ? 0 : Number((f[k] as number).toFixed(1)) }));
  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card className="flex items-center gap-4">
          <ScoreGauge score={det.readiness.score} label="Readiness" />
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Readiness score</p>
            <div className="mt-2"><Badge tone={bandTone(det.readiness.band)}>{det.readiness.band}</Badge></div>
            <p className="mt-2 text-xs text-slate-500">Transparent evidence index (0-100)</p>
          </div>
        </Card>
        <StatCard label="Placement probability" value={det.prediction.available ? pct(prob, 0) : "—"} icon={<Sparkles className="h-5 w-5" />}
          hint={det.prediction.available ? `${det.prediction.label} · ${det.prediction.model_version}` : det.prediction.message ?? "Model unavailable"} />
        <StatCard label="Profile completeness" value={`${num(full.student.profile_completeness, 0)}%`} icon={<ShieldCheck className="h-5 w-5" />} hint={`CGPA ${full.student.cgpa.toFixed(2)} · Semester ${full.student.semester}`} />
        <Card>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Prediction label</p>
          <div className="mt-3"><Badge tone={labelTone(det.prediction.label)}>{det.prediction.label ?? "Unavailable"}</Badge></div>
          <p className="mt-3 text-xs text-slate-500">ML probability is separate from the readiness score. Both support, never replace, human judgement.</p>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Technical readiness" subtitle="Mean assessment percentage per skill area" />
          <div className="space-y-4">{TECH.map(([k, name]) => <ScoreRow key={k} label={name} value={f[k]} />)}</div>
        </Card>
        <Card>
          <SectionTitle title="Assessment performance" subtitle="Across all recorded assessments" />
          <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[["Average", f.assessment_average], ["Recent (last 5)", f.recent_assessment_average], ["Communication", f.communication_score], ["Mock interview", f.mock_interview_score]].map(([l, v]) => (
              <div key={l as string} className="rounded-lg bg-slate-50 p-3 dark:bg-ink-700">
                <p className="text-[11px] uppercase text-slate-500">{l as string}</p>
                <p className="text-xl font-semibold">{num(v as number | null, 0)}</p>
              </div>
            ))}
          </div>
          <div style={{ height: 170 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart} margin={{ left: -20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="score" fill="#06b6d4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-xs text-slate-500">Consistency {num(f.assessment_consistency, 0)}/100 · Improvement {Number(f.improvement_rate ?? 0) >= 0 ? "+" : ""}{num(f.improvement_rate, 1)} pts</p>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Skill gaps" subtitle="Largest gaps between current and target proficiency" />
          <SkillGaps skills={full.skills} limit={detailed ? 12 : 7} />
        </Card>
        <Card>
          <SectionTitle title="Project profile" subtitle={`${full.projects.length} project(s) · ${full.certifications.length} certification(s)`} />
          <div className="mb-4 grid grid-cols-3 gap-3">
            <StatCard label="Projects" value={full.projects.length} icon={<FolderGit2 className="h-5 w-5" />} />
            <StatCard label="Avg quality" value={avgProject === null ? "—" : avgProject.toFixed(0)} icon={<Target className="h-5 w-5" />} />
            <StatCard label="Certs" value={full.certifications.length} icon={<Award className="h-5 w-5" />} />
          </div>
          {full.projects.length === 0 ? <EmptyState title="No projects yet" /> : (
            <ul className="divide-y divide-slate-200 dark:divide-slate-700/60">
              {full.projects.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0"><p className="truncate text-sm font-medium">{p.title}</p><p className="truncate text-xs text-slate-500">{p.technology_stack}</p></div>
                  <Badge tone={p.quality_score >= 70 ? "green" : p.quality_score >= 50 ? "amber" : "slate"}>{p.quality_score.toFixed(0)}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Readiness explanation" subtitle="Which features moved the ML placement probability for this student" />
          {det.explanation ? <ShapChart explanation={det.explanation} /> : <EmptyState title="Explanation unavailable" hint={det.prediction.message ?? "Train the model first."} />}
        </Card>
        <Card>
          <SectionTitle title="Progress over time" subtitle="Stored readiness snapshots (audit trail)" />
          <HistoryChart history={det.history} />
          <div className="mt-4"><SectionTitle title="Readiness dimensions" /></div>
          <DimensionBars dimensions={det.readiness.dimensions} />
        </Card>
      </div>

      {detailed && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="overflow-x-auto">
            <SectionTitle title="Assessments" subtitle={`${full.assessments.length} records`} />
            <table className="w-full">
              <thead><tr><th className="th">Date</th><th className="th">Category</th><th className="th">Type</th><th className="th text-right">Score</th></tr></thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
                {full.assessments.slice(0, 20).map((a) => (
                  <tr key={a.id}><td className="td">{shortDate(a.assessment_date)}</td><td className="td">{a.category.replace(/_/g, " ")}</td><td className="td">{a.assessment_type}</td><td className="td text-right">{a.score}/{a.max_score} <span className="text-slate-400">({a.percentage.toFixed(0)}%)</span></td></tr>
                ))}
              </tbody>
            </table>
            {full.assessments.length > 20 && <p className="pt-2 text-xs text-slate-500">Showing latest 20 of {full.assessments.length}.</p>}
          </Card>
          <Card>
            <SectionTitle title="Certifications" />
            {full.certifications.length === 0 ? <EmptyState title="No certifications" /> : (
              <ul className="divide-y divide-slate-200 dark:divide-slate-700/60">
                {full.certifications.map((c) => <li key={c.id} className="flex justify-between py-2 text-sm"><span>{c.name} <span className="text-slate-500">· {c.issuer}</span></span><span className="text-xs text-slate-500">{shortDate(c.issue_date)}</span></li>)}
              </ul>
            )}
            <div className="mt-6"><SectionTitle title="All skills" subtitle="Current / target proficiency" /></div>
            <div className="flex flex-wrap gap-2">
              {full.skills.map((s) => <Badge key={s.skill_id} tone={s.gap > 0 ? "amber" : "green"}>{s.skill_name} {s.proficiency.toFixed(0)}/{s.target_level.toFixed(0)}</Badge>)}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

export function StudentOverview({ studentId, detailed = false }: { studentId: number; detailed?: boolean }) {
  const full = useAsync(() => studentApi.full(studentId), [studentId]);
  const det = useAsync(() => readinessApi.get(studentId), [studentId]);
  return (
    <Async state={full}>
      {(f) => <Async state={det}>{(d) => <Body full={f} det={d} detailed={detailed} />}</Async>}
    </Async>
  );
}

