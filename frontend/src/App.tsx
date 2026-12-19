import React, { useState } from "react";
import {
  BookOpen,
  Compass,
  Database,
  Loader2,
  MessageSquare,
  Sparkles,
} from "lucide-react";
import { AuthModal } from "./components/AuthModal";
import { AskTab } from "./components/AskTab";
import { EvidenceDrawer } from "./components/EvidenceDrawer";
import { Header } from "./components/Header";
import { PlanTab } from "./components/PlanTab";
import { ReflectionsTab } from "./components/ReflectionsTab";
import { SourcesTab } from "./components/SourcesTab";
import { StoryTab } from "./components/StoryTab";
import { TabKey, useYearLens } from "./hooks/useYearLens";

const TABS: { key: TabKey; label: string; icon: React.ReactNode }[] = [
  { key: "sources", label: "Sources", icon: <Database className="h-4 w-4" aria-hidden="true" /> },
  { key: "reflections", label: "Reflections", icon: <Sparkles className="h-4 w-4" aria-hidden="true" /> },
  { key: "ask", label: "Ask Year", icon: <MessageSquare className="h-4 w-4" aria-hidden="true" /> },
  { key: "plan", label: "Plan", icon: <Compass className="h-4 w-4" aria-hidden="true" /> },
  { key: "story", label: "Story Deck", icon: <BookOpen className="h-4 w-4" aria-hidden="true" /> },
];

export default function App() {
  const yl = useYearLens();
  const [authOpen, setAuthOpen] = useState(false);

  if (!yl.authReady) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 text-slate-200">
        <Loader2 className="h-8 w-8 animate-spin text-sky-400" aria-hidden="true" />
        <p className="mt-3 text-sm font-medium">Initializing isolated YearLens session...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <Header
        workspace={yl.activeWorkspace}
        analysis={yl.analysis}
        user={yl.user}
        onSwitchMode={(mode) => void yl.switchMode(mode)}
        onOpenAuth={() => setAuthOpen(true)}
        onSignOut={() => void yl.handleSignOut()}
      />

      <main id="main-content" className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {/* Workspace Hero & Tab Bar */}
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-extrabold tracking-tight text-white">
              {yl.activeWorkspace?.name || "YearLens Workspace"}
            </h2>
            <p className="text-xs text-slate-400">
              {yl.evidence.length} evidence atoms ·{" "}
              {yl.evidence.filter((e) => e.is_private).length} private (protected) ·{" "}
              {yl.analysis?.data_gaps?.length || 0} gap {(yl.analysis?.data_gaps?.length || 0) === 1 ? "month" : "months"}
            </p>
          </div>

          <nav
            role="tablist"
            aria-label="YearLens sections"
            className="flex flex-wrap gap-1 rounded-2xl border border-slate-800 bg-slate-900/90 p-1"
          >
            {TABS.map((tab) => {
              const active = yl.activeTab === tab.key;
              return (
                <button
                  key={tab.key}
                  id={`tab-${tab.key}`}
                  role="tab"
                  type="button"
                  aria-selected={active}
                  aria-controls={`panel-${tab.key}`}
                  onClick={() => yl.setActiveTab(tab.key)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                    active
                      ? "bg-sky-500 text-slate-950 shadow-sm"
                      : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`}
                >
                  {tab.icon}
                  {tab.label}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Live SSE Analysis Progress Bar */}
        {yl.analysisProgress && (
          <div
            role="status"
            aria-live="polite"
            className="mb-5 rounded-2xl border border-sky-500/35 bg-sky-950/25 p-4"
          >
            <div className="flex items-center justify-between text-xs font-semibold text-sky-200">
              <span>{yl.analysisProgress.label}</span>
              <span>{yl.analysisProgress.pct}%</span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-gradient-to-r from-sky-400 to-emerald-400 transition-all duration-300"
                style={{ width: `${yl.analysisProgress.pct}%` }}
              />
            </div>
          </div>
        )}

        {/* Global Error Banner */}
        {yl.error && (
          <div
            role="alert"
            className="mb-5 flex items-center justify-between rounded-2xl border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-xs text-rose-200"
          >
            <span>{yl.error}</span>
            <button
              type="button"
              onClick={() => yl.setError(null)}
              className="font-bold text-rose-300 hover:text-white"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Active Tab Content */}
        {yl.activeWsId && (
          <div id={`panel-${yl.activeTab}`} role="tabpanel" aria-labelledby={`tab-${yl.activeTab}`}>
            {yl.activeTab === "sources" && (
              <SourcesTab
                wsId={yl.activeWsId}
                evidence={yl.evidence}
                onEvidenceChange={yl.setEvidence}
                onRunAnalysis={() => void yl.runAnalysis(false)}
                onToast={yl.showToast}
              />
            )}
            {yl.activeTab === "reflections" && (
              <ReflectionsTab
                analysis={yl.analysis}
                analyzing={yl.analyzing}
                selectedMonth={yl.selectedMonth}
                onSelectMonth={yl.setSelectedMonth}
                onRunAnalysis={(force) => void yl.runAnalysis(Boolean(force))}
                onOpenCitations={(ids) => yl.setDrawerEvidenceIds(ids)}
                onChallenge={yl.handleChallenge}
              />
            )}
            {yl.activeTab === "ask" && (
              <AskTab
                wsId={yl.activeWsId}
                mode={yl.activeWorkspace?.mode || "personal"}
                onOpenCitations={(ids) => yl.setDrawerEvidenceIds(ids)}
              />
            )}
            {yl.activeTab === "plan" && (
              <PlanTab
                plan={yl.plan}
                busy={yl.busyPlan}
                onGenerate={(force) => void yl.handleGeneratePlan(Boolean(force))}
              />
            )}
            {yl.activeTab === "story" && (
              <StoryTab
                story={yl.story}
                busy={yl.busyStory}
                onGenerate={(force) => void yl.handleGenerateStory(Boolean(force))}
              />
            )}
          </div>
        )}
      </main>

      {/* Slide-over Evidence Drawer */}
      <EvidenceDrawer
        evidenceIds={yl.drawerEvidenceIds}
        allEvidence={yl.evidence}
        onClose={() => yl.setDrawerEvidenceIds(null)}
      />

      {/* Auth Modal */}
      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onSuccess={yl.handleAuthComplete}
      />

      {/* Live Toast */}
      {yl.toast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 right-5 z-40 rounded-xl border border-emerald-500/40 bg-slate-900 px-4 py-2.5 text-xs font-semibold text-emerald-200 shadow-2xl"
        >
          {yl.toast}
        </div>
      )}
    </div>
  );
}
