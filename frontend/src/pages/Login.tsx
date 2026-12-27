import { LineChart, Loader2, ShieldCheck, Sparkles } from "lucide-react";
import { FormEvent, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { homeFor, useAuth } from "../hooks/useAuth";

const DEMO = [
  { role: "Student", email: "student001@placelytics.demo", password: "Student@123" },
  { role: "TPO", email: "tpo@placelytics.demo", password: "Tpo@12345" },
  { role: "Admin", email: "admin@placelytics.demo", password: "Admin@123" },
];

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to={homeFor(user.role)} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const u = await login(email.trim(), password);
      navigate(homeFor(u.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-ink-900 p-12 text-slate-300 lg:flex">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-500/10 blur-3xl" />
        <div className="relative flex items-center gap-3"><div className="rounded-lg bg-brand-500/15 p-2 text-brand-300"><Sparkles className="h-6 w-6" /></div><span className="text-xl font-semibold text-white">Placelytics</span></div>
        <div className="relative space-y-6">
          <h1 className="text-4xl font-semibold leading-tight text-white">AI-powered campus<br />placement intelligence</h1>
          <p className="max-w-md text-slate-400">Turn academic, technical and assessment data into readiness scores, explainable predictions and company-ready shortlists — the bridge between colleges and recruiters.</p>
          <ul className="space-y-3 text-sm">
            <li className="flex items-center gap-3"><LineChart className="h-4 w-4 text-brand-400" /> Readiness score + skill-gap analytics</li>
            <li className="flex items-center gap-3"><ShieldCheck className="h-4 w-4 text-brand-400" /> Explainable ML (SHAP) — decision support, not decisions</li>
          </ul>
        </div>
      </div>
      <div className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <h2 className="text-2xl font-semibold text-slate-900 dark:text-white">Sign in</h2>
          <p className="mt-1 text-sm text-slate-500">Use your Placelytics account.</p>
          <form onSubmit={submit} className="mt-6 space-y-4">
            <label className="block"><span className="label">Email</span><input className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
            <label className="block"><span className="label">Password</span><input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
            {error && <p className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300" role="alert">{error}</p>}
            <button className="btn-primary w-full" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />}Sign in</button>
          </form>
          <div className="mt-8 rounded-xl border border-dashed border-slate-300 p-4 dark:border-slate-600">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Demo accounts (development only)</p>
            <div className="space-y-1.5">
              {DEMO.map((d) => (
                <button key={d.role} type="button" onClick={() => { setEmail(d.email); setPassword(d.password); }} className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-ink-700">
                  <span className="font-medium">{d.role}</span><span className="text-xs text-slate-500">{d.email}</span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-[11px] text-slate-500">Click a row to fill the form.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
