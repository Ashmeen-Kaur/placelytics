import type { Dimension } from "../types";
import { scoreColor } from "../utils/format";
import { ProgressBar } from "./ui";

export function DimensionBars({ dimensions }: { dimensions: Dimension[] }) {
  return (
    <div className="space-y-3">
      {dimensions.map((d) => (
        <div key={d.key} title={d.description}>
          <div className="mb-1 flex justify-between text-sm">
            <span>{d.label} <span className="text-xs text-slate-400">({d.weight}%)</span></span>
            <span className="text-xs text-slate-500">{d.value.toFixed(0)}/100 → <b className="text-slate-800 dark:text-slate-100">{d.contribution.toFixed(1)}</b> pts</span>
          </div>
          <ProgressBar value={d.value} color={scoreColor(d.value)} />
        </div>
      ))}
    </div>
  );
}
