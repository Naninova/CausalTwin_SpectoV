"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  Cpu,
  Database,
  FolderKanban,
  GitBranch,
  LayoutDashboard,
  Lightbulb,
  Menu,
  Sliders,
  Sparkles,
  Target,
  TrendingUp,
  Workflow,
  X,
} from "lucide-react";
import { CausalTwinLogo } from "./Logo";
import { api } from "@/lib/api";
import { tfiFetch } from "@/lib/tfiApi";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { HealthResponse } from "@/types/api";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, stage: "Overview" },
  { href: "/projects", label: "Projects", icon: FolderKanban, stage: "Workspace" },
  { href: "/datasets", label: "Datasets", icon: Database, stage: "Ingest" },
  { href: "/analysis", label: "Analysis", icon: Activity, stage: "Detect" },
  { href: "/causal-graph", label: "Causal Graph", icon: GitBranch, stage: "Discover" },
  { href: "/simulator", label: "Simulator", icon: Sliders, stage: "Scenario" },
  { href: "/recommendations", label: "Recommendations", icon: Lightbulb, stage: "Act" },
  { href: "/failure-branches", label: "Failure Branch Explorer", icon: Workflow, stage: "Branches" },
  { href: "/jarvis", label: "JARVIS Assistant", icon: Bot, stage: "Assistant" },
  { href: "/what-if", label: "What-if Intervention Simulator", icon: Sparkles, stage: "Causal do(X)" },
  { href: "/predictive-simulator", label: "Predictive Sensor Simulator", icon: TrendingUp, stage: "Forecast" },
  { href: "/optimization", label: "Intervention Optimization Engine", icon: Target, stage: "Minimal" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [tfiOnline, setTfiOnline] = useState<boolean | null>(null);
  const { projects, activeProjectId, setActiveProjectId } = useActiveProject();

  useEffect(() => {
    let mounted = true;
    const loadHealth = async () => {
      try {
        const res = await api.health();
        if (mounted) {
          setHealth(res);
          setHealthError(false);
        }
      } catch {
        if (mounted) setHealthError(true);
      }
      try {
        await tfiFetch("/health");
        if (mounted) setTfiOnline(true);
      } catch {
        if (mounted) setTfiOnline(false);
      }
    };
    loadHealth();
    const timer = setInterval(loadHealth, 30000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  const activeProjects = projects.filter((p) => p.status === "active");

  const renderNav = (onNavigate?: () => void) => (
    <nav className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const active =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={`group flex items-center justify-between rounded-lg px-3 py-2.5 text-sm transition-colors border ${
              active
                ? "bg-cyan-500/10 text-cyan-300 border-cyan-500/30 font-medium"
                : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border-transparent"
            }`}
          >
            <span className="flex items-center gap-3 min-w-0">
              <Icon
                className={`h-4 w-4 shrink-0 ${
                  active ? "text-cyan-400" : "text-slate-500 group-hover:text-slate-300"
                }`}
              />
              <span className="truncate">{item.label}</span>
            </span>
            <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500">
              {item.stage}
            </span>
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div
      className="min-h-screen bg-obsidian text-slate-100 flex"
      style={{
        backgroundImage:
          "radial-gradient(circle at 18% 12%, rgba(59, 130, 246, 0.14), transparent 36%), radial-gradient(circle at 85% 18%, rgba(139, 92, 246, 0.14), transparent 38%)",
      }}
    >
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-slate-800/80 bg-navy-950/95">
        <div className="flex h-16 items-center border-b border-slate-800/80 px-4">
          <CausalTwinLogo />
        </div>
        {renderNav()}
        <div className="border-t border-slate-800/80 p-4 space-y-2.5">
          <div className="rounded-lg border border-slate-800 bg-navy-900/70 p-3">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-400 font-medium">Workflow Pipeline</span>
              <Cpu className="h-3.5 w-3.5 text-cyan-400" />
            </div>
            <p className="mt-1.5 text-[11px] font-mono tracking-tight text-slate-300">
              DETECT → UNDERSTAND → EXPERIMENT → ACT
            </p>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 flex-col bg-navy-950 border-r border-slate-800">
            <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
              <CausalTwinLogo />
              <button
                onClick={() => setMobileOpen(false)}
                className="rounded-md p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                aria-label="Close navigation menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNav(() => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-800/80 bg-navy-950/90 backdrop-blur-md px-4 sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg border border-slate-800 bg-navy-900 p-2 text-slate-300 hover:text-slate-100"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="hidden sm:block min-w-0">
              <p className="text-xs font-medium text-slate-200 truncate">
                CausalTwin — AI That Discovers Why a System Is Failing
              </p>
              <p className="text-[11px] text-slate-500 truncate">
                From sensor anomalies to evidence-based failure investigation
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <div className="hidden md:flex items-center gap-2">
              <span className="text-[11px] text-slate-400">Project:</span>
              <select
                value={activeProjectId || ""}
                onChange={(e) => setActiveProjectId(e.target.value || null)}
                aria-label="Active investigation project"
                className="rounded-lg border border-slate-700/80 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-200 focus:border-cyan-500/70 focus:outline-none max-w-[200px]"
              >
                <option value="">No project selected</option>
                {activeProjects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div
              title={
                health
                  ? `Core API ${health.status} • DB ${health.database_ok ? "OK" : "Error"} • TFI Engine ${tfiOnline ? "Online" : "Offline"}`
                  : "Checking backend health"
              }
              className={`flex items-center gap-2 rounded-full border px-3 py-1 text-[11px] font-medium ${
                healthError
                  ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                  : health?.status === "ok"
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border-slate-700 bg-navy-900 text-slate-400"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  healthError
                    ? "bg-rose-400"
                    : health?.status === "ok"
                    ? "bg-emerald-400"
                    : "bg-slate-500"
                }`}
              />
              <span className="hidden sm:inline">
                {healthError
                  ? "API Offline"
                  : health?.status === "ok"
                  ? `Backend Online v${health.version}`
                  : "Connecting..."}
              </span>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
