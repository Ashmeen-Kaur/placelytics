import type { StudentSkill } from "../types";
import { EmptyState, ProgressBar } from "./ui";

export function SkillGaps({ skills, limit }: { skills: StudentSkill[]; limit?: number }) {
  const rows = [...skills].sort((a, b) => b.gap - a.gap).slice(0, limit ?? skills.length);
  if (!rows.length) return <EmptyState title="No skills recorded yet" hint="Add skills with a current and target level to see gaps." />;
  return (
    <div className="space-y-3">
      {rows.map((s) => (
        <div key={s.skill_id}>
          <div className="mb-1 flex items-center justify-between text-sm">
            <span className="font-medium text-slate-800 dark:text-slate-100">{s.skill_name}</span>
            <span className="text-xs text-slate-500">
              {s.proficiency.toFixed(0)} / target {s.target_level.toFixed(0)}
              {s.gap > 0 ? <span className="ml-2 font-semibold text-rose-500">gap {s.gap.toFixed(0)}</span> : <span className="ml-2 font-semibold text-emerald-500">on target</span>}
            </span>
          </div>
          <ProgressBar value={s.proficiency} target={s.target_level} color={s.gap > 0 ? "#f59e0b" : "#10b981"} />
        </div>
      ))}
    </div>
  );
}
