import { Briefcase, Building2, GraduationCap, LayoutDashboard, LineChart, LogOut, Menu, Moon, Settings2, Sparkles, Sun, Target, Users, Wrench, X, FolderGit2, ClipboardList, Bot, Lightbulb, FileText, FlaskConical, Database, BookOpen, Cpu, UserPlus } from "lucide-react";
import { ReactNode, useState } from "react";
import { Navigate, NavLink, Outlet, useNavigate } from "react-router-dom";
import { Loading } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";
import type { Role } from "../types";
import { cn } from "../utils/format";

interface NavItem { to: string; label: string; icon: ReactNode }

const NAV: Record<Role, NavItem[]> = {
  STUDENT: [
    { to: "/student/dashboard", label: "Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: "/student/skills", label: "Skills", icon: <Wrench className="h-4 w-4" /> },
    { to: "/student/assessments", label: "Assessments", icon: <ClipboardList className="h-4 w-4" /> },
    { to: "/student/projects", label: "Projects", icon: <FolderGit2 className="h-4 w-4" /> },
    { to: "/student/readiness", label: "Readiness", icon: <Target className="h-4 w-4" /> },
    { to: "/student/recommendations", label: "Recommendations", icon: <Lightbulb className="h-4 w-4" /> },
    { to: "/student/companies", label: "Company matches", icon: <Building2 className="h-4 w-4" /> },
    { to: "/student/resume", label: "Resume analysis", icon: <FileText className="h-4 w-4" /> },
    { to: "/assistant", label: "AI assistant", icon: <Bot className="h-4 w-4" /> },
  ],
  TPO: [
    { to: "/tpo/dashboard", label: "Placement analytics", icon: <LineChart className="h-4 w-4" /> },
    { to: "/tpo/students", label: "Students", icon: <GraduationCap className="h-4 w-4" /> },
    { to: "/tpo/students/new", label: "Add student", icon: <UserPlus className="h-4 w-4" /> },
    { to: "/tpo/companies", label: "Companies", icon: <Building2 className="h-4 w-4" /> },
    { to: "/tpo/interventions", label: "Training analytics", icon: <FlaskConical className="h-4 w-4" /> },
    { to: "/assistant", label: "AI assistant", icon: <Bot className="h-4 w-4" /> },
  ],
  FACULTY: [
    { to: "/tpo/dashboard", label: "Placement analytics", icon: <LineChart className="h-4 w-4" /> },
    { to: "/tpo/students", label: "Students", icon: <GraduationCap className="h-4 w-4" /> },
    { to: "/tpo/companies", label: "Companies", icon: <Building2 className="h-4 w-4" /> },
    { to: "/tpo/interventions", label: "Training analytics", icon: <FlaskConical className="h-4 w-4" /> },
    { to: "/assistant", label: "AI assistant", icon: <Bot className="h-4 w-4" /> },
  ],
  ADMIN: [
    { to: "/admin/dashboard", label: "System overview", icon: <Settings2 className="h-4 w-4" /> },
    { to: "/tpo/dashboard", label: "Placement analytics", icon: <LineChart className="h-4 w-4" /> },
    { to: "/tpo/students", label: "Students", icon: <Users className="h-4 w-4" /> },
    { to: "/tpo/students/new", label: "Add student", icon: <UserPlus className="h-4 w-4" /> },
    { to: "/tpo/companies", label: "Companies", icon: <Briefcase className="h-4 w-4" /> },
    { to: "/tpo/interventions", label: "Training analytics", icon: <FlaskConical className="h-4 w-4" /> },
    { to: "/admin/import", label: "Data import", icon: <Database className="h-4 w-4" /> },
    { to: "/admin/documents", label: "Knowledge documents", icon: <BookOpen className="h-4 w-4" /> },
    { to: "/admin/models", label: "Model management", icon: <Cpu className="h-4 w-4" /> },
    { to: "/assistant", label: "AI assistant", icon: <Bot className="h-4 w-4" /> },
  ],
};

export function AppLayout() {
  const { user, loading, logout } = useAuth();
  const { dark, toggle } = useTheme();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  if (loading) return <Loading label="Checking session…" />;
  if (!user) return <Navigate to="/login" replace />;
  const items = NAV[user.role];

  const sidebar = (
    <aside className="flex h-full w-64 flex-col bg-ink-900 text-slate-300">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <div className="rounded-lg bg-brand-500/15 p-2 text-brand-300"><Sparkles className="h-5 w-5" /></div>
        <div><p className="text-base font-semibold leading-none text-white">Placelytics</p><p className="mt-1 text-[10px] uppercase tracking-widest text-slate-500">Placement intelligence</p></div>
      </div>
      <nav className="flex-1 space-y-1 px-3 py-2">
        {items.map((i) => (
          <NavLink key={i.to} to={i.to} onClick={() => setOpen(false)}
            className={({ isActive }) => cn("flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition", isActive ? "bg-brand-500/15 text-brand-300" : "hover:bg-white/5 hover:text-white")}>
            {i.icon}{i.label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-white/10 p-4 text-xs text-slate-500">Decision-support only. Humans make the final placement decisions.</div>
    </aside>
  );

  return (
    <div className="flex min-h-screen">
      <div className="sticky top-0 hidden h-screen md:block">{sidebar}</div>
      {open && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-slate-900/60" onClick={() => setOpen(false)} />
          <div className="relative h-full w-64">{sidebar}</div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white/80 px-4 py-3 backdrop-blur dark:border-slate-700/60 dark:bg-ink-900/80 md:px-8">
          <button className="rounded p-2 md:hidden" onClick={() => setOpen((o) => !o)} aria-label="Toggle menu">{open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}</button>
          <div className="hidden text-sm text-slate-500 md:block">AI-powered campus placement intelligence</div>
          <div className="flex items-center gap-3">
            <button className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-ink-700" onClick={toggle} aria-label="Toggle theme">{dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}</button>
            <div className="text-right leading-tight"><p className="text-sm font-medium text-slate-900 dark:text-white">{user.name}</p><p className="text-[11px] uppercase tracking-wide text-slate-500">{user.role}</p></div>
            <button className="btn-ghost !px-2.5" onClick={() => { logout(); navigate("/login"); }} aria-label="Log out"><LogOut className="h-4 w-4" /></button>
          </div>
        </header>
        <main className="flex-1 px-4 py-6 md:px-8"><div className="mx-auto max-w-7xl"><Outlet /></div></main>
      </div>
    </div>
  );
}
