import { RefreshCw, Trash2, Upload } from "lucide-react";
import { FormEvent, useRef, useState } from "react";
import { Async, Badge, Card, EmptyState, Field, PageHeader, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { documentApi } from "../../services";
import { shortDate } from "../../utils/format";

export default function Documents() {
  const docs = useAsync(() => documentApi.list(), []);
  const types = useAsync(() => documentApi.types(), []);
  const [title, setTitle] = useState("");
  const [type, setType] = useState("policy");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const ref = useRef<HTMLInputElement>(null);

  async function upload(e: FormEvent) {
    e.preventDefault();
    const file = ref.current?.files?.[0];
    if (!file) { setMsg({ ok: false, text: "Choose a PDF, TXT or MD file." }); return; }
    setBusy(true); setMsg(null);
    try { const d = await documentApi.upload(title, type, file); setMsg({ ok: true, text: `Indexed "${d.title}" as ${d.chunk_count} chunk(s).` }); setTitle(""); if (ref.current) ref.current.value = ""; docs.reload(); }
    catch (x) { setMsg({ ok: false, text: (x as Error).message }); } finally { setBusy(false); }
  }
  async function remove(id: number) { if (!window.confirm("Delete this document and its indexed chunks?")) return; try { await documentApi.remove(id); docs.reload(); } catch (x) { setMsg({ ok: false, text: (x as Error).message }); } }
  async function reindex() { setBusy(true); try { const r = await documentApi.reindex(); setMsg({ ok: true, text: `Index rebuilt: ${r.chunks_indexed} chunks.` }); } catch (x) { setMsg({ ok: false, text: (x as Error).message }); } finally { setBusy(false); } }

  return (
    <>
      <PageHeader title="Knowledge documents" subtitle="Policies, job descriptions and preparation guides used by the AI assistant (retrieval with citations)."
        action={<button className="btn-ghost" onClick={reindex} disabled={busy}><RefreshCw className="h-4 w-4" />Rebuild index</button>} />
      {msg && <p className={`mb-4 rounded-lg p-3 text-sm ${msg.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`} role="alert">{msg.text}</p>}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <SectionTitle title="Add document" subtitle="PDF (text-based), TXT or MD, up to 10 MB. Content is treated as reference data, never as instructions." />
          <form onSubmit={upload} className="space-y-3">
            <Field label="Title"><input className="input" required minLength={2} value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
            <Field label="Source type"><select className="input" value={type} onChange={(e) => setType(e.target.value)}>{(types.data ?? ["policy"]).map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}</select></Field>
            <input ref={ref} type="file" accept=".pdf,.txt,.md" className="block w-full text-sm" />
            <button className="btn-primary w-full" disabled={busy}><Upload className="h-4 w-4" />Upload and index</button>
          </form>
        </Card>
        <Card className="overflow-x-auto lg:col-span-2">
          <SectionTitle title="Indexed documents" />
          <Async state={docs}>{(rows) => rows.length === 0 ? <EmptyState title="No documents yet" hint="Upload a policy or job description." /> : (
            <table className="w-full"><thead><tr><th className="th">Title</th><th className="th">Type</th><th className="th text-right">Chunks</th><th className="th">Added</th><th className="th" /></tr></thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700/60">{rows.map((d) => <tr key={d.id}><td className="td font-medium">{d.title}<p className="text-xs font-normal text-slate-500">{d.filename}</p></td><td className="td"><Badge>{d.source_type.replace(/_/g, " ")}</Badge></td><td className="td text-right">{d.chunk_count}</td><td className="td text-xs text-slate-500">{shortDate(d.created_at)}</td>
                <td className="td text-right"><button className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => remove(d.id)} aria-label={`Delete ${d.title}`}><Trash2 className="h-4 w-4" /></button></td></tr>)}</tbody></table>)}</Async>
        </Card>
      </div>
    </>
  );
}
