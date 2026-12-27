import { ArrowDown, ArrowUp, Download, Search, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Async, Badge, Card, EmptyState, PageHeader, Pagination } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { analyticsApi, dataApi, studentApi } from "../../services";
import { bandTone, labelTone, num, pct } from "../../utils/format";

const COLS: [string, string][] = [["name", "Student"], ["department", "Dept"], ["batch", "Batch"], ["cgpa", "CGPA"], ["readiness", "Readiness"], ["probability", "ML prob."]];

export default function Students() {
  const nav = useNavigate();
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [department, setDepartment] = useState("");
  const [batch, setBatch] = useState<number | "">("");
  const [band, setBand] = useState("");
  const [placed, setPlaced] = useState<"" | "true" | "false">("");
  const [sort, setSort] = useState("readiness");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const filters = useAsync(() => analyticsApi.filters(), []);

  useEffect(() => { const t = setTimeout(() => { setQ(search); setPage(1); }, 300); return () => clearTimeout(t); }, [search]);
  const state = useAsync(() => studentApi.list({ search: q, department, batch, band, placed, sort, order, page, page_size: 15 }), [q, department, batch, band, placed, sort, order, page]);

  function toggle(col: string) { if (sort === col) setOrder(order === "asc" ? "desc" : "asc"); else { setSort(col); setOrder("desc"); } setPage(1); }
  const reset = (fn: () => void) => { fn(); setPage(1); };

  return (
    <>
      <PageHeader title="Students" subtitle="Search, filter and open any student to inspect readiness, skill gaps and explanations."
        action={<div className="flex gap-2"><Link to="/tpo/students/new" className="btn-primary"><UserPlus className="h-4 w-4" />Add student</Link><button className="btn-ghost" onClick={() => dataApi.exportStudents().catch((e) => window.alert((e as Error).message))}><Download className="h-4 w-4" />Export readiness CSV</button></div>} />
      <Card className="mb-4">
        <div className="grid gap-3 md:grid-cols-5">
          <div className="relative md:col-span-2"><Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" /><input className="input !pl-9" placeholder="Search name or student ID" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search students" /></div>
          <select className="input" value={department} onChange={(e) => reset(() => setDepartment(e.target.value))} aria-label="Department"><option value="">All departments</option>{filters.data?.departments.map((d) => <option key={d}>{d}</option>)}</select>
          <select className="input" value={batch} onChange={(e) => reset(() => setBatch(e.target.value ? Number(e.target.value) : ""))} aria-label="Batch"><option value="">All batches</option>{filters.data?.batches.map((b) => <option key={b}>{b}</option>)}</select>
          <select className="input" value={band} onChange={(e) => reset(() => setBand(e.target.value))} aria-label="Readiness band"><option value="">All readiness bands</option><option>Placement Ready</option><option>Developing</option><option>Needs Support</option></select>
        </div>
        <div className="mt-3 flex items-center gap-3 text-sm">
          <span className="text-slate-500">Outcome:</span>
          {([["", "All"], ["true", "Placed"], ["false", "Not placed"]] as const).map(([v, l]) => <button key={v} onClick={() => reset(() => setPlaced(v))} className={placed === v ? "btn-primary !py-1" : "btn-ghost !py-1"}>{l}</button>)}
        </div>
      </Card>
      <Card className="overflow-x-auto !p-0">
        <Async state={state}>
          {(p) => p.items.length === 0 ? <EmptyState title="No students match these filters" hint="Try clearing a filter or the search box." /> : (
            <>
              <table className="w-full">
                <thead><tr className="border-b border-slate-200 dark:border-slate-700/60">
                  {COLS.map(([k, label]) => <th key={k} className="th cursor-pointer select-none" onClick={() => toggle(k)}><span className="inline-flex items-center gap-1">{label}{sort === k && (order === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}</span></th>)}
                  <th className="th">Band</th><th className="th">Outcome</th>
                </tr></thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">
                  {p.items.map((s) => (
                    <tr key={s.id} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-ink-700/60" onClick={() => nav(`/tpo/students/${s.id}`)}>
                      <td className="td"><p className="font-medium">{s.name}</p><p className="text-xs text-slate-500">{s.student_id}</p></td>
                      <td className="td">{s.department}</td><td className="td">{s.batch}</td><td className="td">{s.cgpa.toFixed(2)}</td>
                      <td className="td font-semibold">{num(s.readiness_score, 1)}</td>
                      <td className="td">{s.prediction_probability === null ? "—" : <Badge tone={labelTone(s.prediction_label)}>{pct(s.prediction_probability)}</Badge>}</td>
                      <td className="td">{s.readiness_band ? <Badge tone={bandTone(s.readiness_band)}>{s.readiness_band}</Badge> : "—"}</td>
                      <td className="td">{s.placed ? <Badge tone="green">Placed</Badge> : <span className="text-slate-400">—</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <Pagination page={p.page} pages={p.pages} total={p.total} onChange={setPage} />
            </>
          )}
        </Async>
      </Card>
    </>
  );
}
