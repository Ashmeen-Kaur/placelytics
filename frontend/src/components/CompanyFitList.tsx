import { CheckCircle2, XCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { useAsync } from "../hooks/useAsync";
import { companyApi } from "../services";
import { Async, Badge, EmptyState, ProgressBar } from "./ui";

/** Eligibility and match score of one student against every company (rule-based, transparent). */
export function CompanyFitList({ studentId, linkToCompany = false }: { studentId: number; linkToCompany?: boolean }) {
  const state = useAsync(() => companyApi.fit(studentId), [studentId]);
  return (
    <Async state={state}>
      {(rows) => rows.length === 0 ? <EmptyState title="No companies available" /> : (
        <ul className="divide-y divide-slate-200 dark:divide-slate-700/60">
          {rows.map(({ company, match }) => (
            <li key={company.id} className="py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {match.eligible ? <CheckCircle2 className="h-4 w-4 text-emerald-500" /> : <XCircle className="h-4 w-4 text-rose-400" />}
                  {linkToCompany ? <Link className="font-medium hover:underline" to={`/tpo/companies/${company.id}`}>{company.name}</Link> : <span className="font-medium">{company.name}</span>}
                  <span className="text-xs text-slate-500">{company.role}</span>
                </div>
                <div className="flex items-center gap-2"><Badge tone={match.eligible ? "green" : "red"}>{match.eligible ? "Eligible" : "Not eligible"}</Badge><span className="w-14 text-right text-sm font-semibold">{match.overall_match.toFixed(0)}%</span></div>
              </div>
              <div className="mt-2"><ProgressBar value={match.overall_match} color={match.eligible ? "#10b981" : "#94a3b8"} /></div>
              <p className="mt-1.5 text-xs text-slate-500">{match.reasons[0]}</p>
            </li>
          ))}
        </ul>
      )}
    </Async>
  );
}
