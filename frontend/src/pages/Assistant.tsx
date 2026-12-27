import { Send, ShieldAlert } from "lucide-react";
import { FormEvent, useRef, useState } from "react";
import { Badge, Card, PageHeader } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useAuth } from "../hooks/useAuth";
import { assistantApi } from "../services";
import type { AssistantAnswer } from "../types";

interface Turn { q: string; a?: AssistantAnswer; error?: string }

const STUDENT_EXAMPLES = ["What should I improve this week?", "Which companies match my current skills?", "Which required skills am I missing for Nimbus Systems?", "Summarize my latest assessment progress."];
const STAFF_EXAMPLES = ["Which students have readiness below 50?", "Which skills have the largest gaps in the AIML department?", "Which students best match Nimbus Systems, and why?", "Which departments show the greatest improvement?"];

export default function Assistant() {
  const { user } = useAuth();
  const status = useAsync(() => assistantApi.status(), []);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const examples = user?.role === "STUDENT" ? STUDENT_EXAMPLES : STAFF_EXAMPLES;

  async function ask(text: string) {
    const question = text.trim();
    if (question.length < 3) return;
    setBusy(true); setQ("");
    setTurns((t) => [...t, { q: question }]);
    try { const a = await assistantApi.ask(question); setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, a } : x))); }
    catch (e) { setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: (e as Error).message } : x))); }
    finally { setBusy(false); setTimeout(() => end.current?.scrollIntoView({ behavior: "smooth" }), 50); }
  }

  return (
    <>
      <PageHeader title="AI career assistant" subtitle="Answers are built from live database facts and cited documents. Conversation is kept in this browser tab only."
        action={turns.length > 0 ? <button className="btn-ghost" onClick={() => setTurns([])}>Clear conversation</button> : undefined} />
      {status.data && !status.data.available && (
        <p className="mb-4 flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-500/10 dark:text-amber-200"><ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />{status.data.message} You will still get database facts and document excerpts below.</p>
      )}
      <Card className="mb-4">
        <p className="label">Try asking</p>
        <div className="flex flex-wrap gap-2">{examples.map((e) => <button key={e} className="btn-ghost !py-1 text-xs" onClick={() => ask(e)} disabled={busy}>{e}</button>)}</div>
      </Card>
      <div className="space-y-4">
        {turns.map((t, i) => (
          <div key={i} className="space-y-2">
            <div className="ml-auto max-w-xl rounded-xl bg-brand-600 px-4 py-2 text-sm text-white">{t.q}</div>
            <Card>
              {!t.a && !t.error && <p className="text-sm text-slate-500">Thinking…</p>}
              {t.error && <p className="text-sm text-rose-600" role="alert">{t.error}</p>}
              {t.a && (
                <div className="space-y-3 text-sm">
                  <div><Badge tone={t.a.answer_source === "llm" ? "blue" : "slate"}>{t.a.labels.answer}</Badge><p className="mt-2 whitespace-pre-wrap">{t.a.answer}</p></div>
                  {t.a.facts.length > 0 && <div><p className="label">{t.a.labels.facts}</p>{t.a.facts.map((f, k) => <div key={k} className="mb-2 rounded-lg bg-slate-50 p-3 dark:bg-ink-700"><p className="font-medium">{f.title}</p><ul className="mt-1 space-y-0.5">{f.lines.map((l, j) => <li key={j}>• {l}</li>)}</ul></div>)}</div>}
                  {t.a.sources.length > 0 && <div><p className="label">{t.a.labels.sources}</p>{t.a.sources.map((s) => <p key={s.n} className="mb-1 text-xs text-slate-600 dark:text-slate-300"><b>[{s.n}] {s.title}</b>{s.page ? ` (p.${s.page})` : ""} · {s.source_type.replace("_", " ")} · relevance {s.score.toFixed(2)}<br />{s.snippet}…</p>)}</div>}
                  {t.a.warnings.map((w, k) => <p key={k} className="text-xs text-amber-700 dark:text-amber-300">⚠ {w}</p>)}
                  <p className="text-[11px] text-slate-400">{t.a.disclaimer}</p>
                </div>
              )}
            </Card>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={(e: FormEvent) => { e.preventDefault(); ask(q); }} className="sticky bottom-4 mt-4 flex gap-2">
        <input className="input" maxLength={500} placeholder="Ask about your readiness, companies, skills or placement policies…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Question" />
        <button className="btn-primary" disabled={busy || q.trim().length < 3}><Send className="h-4 w-4" />Ask</button>
      </form>
    </>
  );
}
