import { ChevronDown, ChevronUp } from "lucide-react";
import { useState } from "react";
import { Async, Badge, Card, EmptyState, PageHeader, ProgressBar } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useAuth } from "../../hooks/useAuth";
import { companyApi } from "../../services";
import type { CompanyFit } from "../../types";

function Row({ f }: { f: CompanyFit }) {
  const [open, setOpen] = useState(false);
  const m = f.match;
  return (
    <li className="rounded-xl border border-slate-200 p-4 dark:border-slate-700/60">
      <button className="flex w-full items-center justify-between gap-3 text-left" onClick={() => setOpen(!open)}>
        <div><p className="font-medium">{f.company.name} <span className="text-sm font-normal text-slate-500">· {f.company.role}</span></p>
          <div className="mt-1 flex flex-wrap gap-2"><Badge tone={m.eligible ? "green" : "red"}>{m.eligible ? "Eligible" : "Not eligible"}</Badge>{!m.meets_readiness && <Badge tone="amber">Below readiness minimum</Badge>}</div></div>
        <div className="flex items-center gap-3"><span className="text-xl font-semibold">{m.overall_match.toFixed(0)}</span>{open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}</div>
      </button>
      <div className="mt-2"><ProgressBar value={m.overall_match} color={m.eligible ? "#10b981" : "#94a3b8"} /></div>
      {open && (
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div><p className="label">Score breakdown</p>{Object.entries(m.breakdown).map(([k, v]) => <div key={k} className="mb-1.5 flex justify-between text-sm"><span className="capitalize">{k} <span className="text-xs text-slate-400">({(v.weight * 100).toFixed(0)}%)</span></span><span>{v.component.toFixed(0)} → <b>{v.points.toFixed(1)}</b> pts</span></div>)}</div>
          <div><p className="label">Why</p><ul className="space-y-1 text-sm">{m.reasons.map((r, i) => <li key={i}>• {r}</li>)}</ul>
            {m.improvements.length > 0 && <><p className="label mt-3">How to improve</p><ul className="space-y-1 text-sm">{m.improvements.map((r, i) => <li key={i}>• {r}</li>)}</ul></>}</div>
        </div>
      )}
    </li>
  );
}

export default function StudentCompanies() {
  const { user } = useAuth();
  const sid = user?.student_pk ?? 0;
  const state = useAsync(() => companyApi.fit(sid), [sid]);
  if (!sid) return <EmptyState title="No student profile is linked to this account" />;
  return (
    <>
      <PageHeader title="Company matches" subtitle="Rule-based eligibility and match score for each company. Decision support only, not a hiring decision." />
      <Card><Async state={state}>{(rows) => rows.length === 0 ? <EmptyState title="No companies available" /> : <ul className="space-y-3">{rows.map((f) => <Row key={f.company.id} f={f} />)}</ul>}</Async></Card>
    </>
  );
}
