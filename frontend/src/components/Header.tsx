import React from "react";
import { LogOut, ShieldCheck, Sparkles, User as UserIcon, Users, Zap } from "lucide-react";
import { AnalysisResponse, User, Workspace } from "../api/client";

interface HeaderProps {
  workspace: Workspace | null;
  analysis: AnalysisResponse | null;
  user: User | null;
  onSwitchMode: (mode: "personal" | "team") => void;
  onOpenAuth: () => void;
  onSignOut: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  workspace,
  analysis,
  user,
  onSwitchMode,
  onOpenAuth,
  onSignOut,
}) => {
  const mode = workspace?.mode || "personal";
  const modelLabel = analysis?.model_used || (workspace?.gemini_configured ? workspace.primary_model : "heuristic");

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 via-indigo-500 to-emerald-400 text-slate-950 shadow-lg shadow-sky-500/20">
            <Sparkles className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-white">YearLens</h1>
              <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                v2 · Fast Engine
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Evidence-grounded year-in-review · exact citations · hard privacy gate
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Personal / Team Mode Switcher */}
          <div
            className="inline-flex rounded-xl border border-slate-800 bg-slate-900 p-0.5"
            role="group"
            aria-label="Reflection mode switcher"
          >
            <button
              type="button"
              onClick={() => onSwitchMode("personal")}
              aria-pressed={mode === "personal"}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                mode === "personal"
                  ? "bg-sky-500 text-slate-950"
                  : "text-slate-300 hover:text-white"
              }`}
            >
              <UserIcon className="h-3.5 w-3.5" aria-hidden="true" />
              Personal
            </button>
            <button
              type="button"
              onClick={() => onSwitchMode("team")}
              aria-pressed={mode === "team"}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                mode === "team"
                  ? "bg-indigo-500 text-white"
                  : "text-slate-300 hover:text-white"
              }`}
            >
              <Users className="h-3.5 w-3.5" aria-hidden="true" />
              Team Retro
            </button>
          </div>

          {/* Model + Cache Status Badge */}
          <div
            className="hidden items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 md:inline-flex"
            title="Active inference engine and cache status"
          >
            <Zap className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
            <span className="font-mono text-[11px]">{modelLabel}</span>
            {analysis?.cached && (
              <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-bold text-emerald-300">
                CACHED {analysis.latency_ms}ms
              </span>
            )}
          </div>

          {/* Auth / Session Controls */}
          <div className="inline-flex items-center gap-1.5">
            {user?.is_demo ? (
              <button
                type="button"
                onClick={onOpenAuth}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-200 transition hover:border-sky-500/60 hover:text-white"
              >
                <ShieldCheck className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
                Save Account
              </button>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/30 bg-emerald-950/40 px-3 py-1.5 text-xs font-medium text-emerald-200">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                {user?.display_name || "Signed in"}
              </span>
            )}
            <button
              type="button"
              onClick={onSignOut}
              aria-label="Reset session or sign out"
              title="Sign out / fresh demo session"
              className="rounded-xl border border-slate-800 bg-slate-900 p-1.5 text-slate-400 transition hover:border-slate-600 hover:text-white"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};
