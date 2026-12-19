import { useCallback, useEffect, useState } from "react";
import {
  AnalysisProgressEvent,
  AnalysisResponse,
  api,
  ChallengeResponse,
  Evidence,
  getStoredToken,
  PlanResponse,
  setStoredToken,
  StoryResponse,
  User,
  Workspace,
} from "../api/client";

export type TabKey = "sources" | "reflections" | "ask" | "plan" | "story";

export function useYearLens() {
  const [user, setUser] = useState<User | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWsId, setActiveWsId] = useState<string | null>(null);

  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [story, setStory] = useState<StoryResponse | null>(null);

  const [activeTab, setActiveTab] = useState<TabKey>("reflections");
  const [selectedMonth, setSelectedMonth] = useState<string | null>(null);
  const [drawerEvidenceIds, setDrawerEvidenceIds] = useState<string[] | null>(null);

  const [analyzing, setAnalyzing] = useState(false);
  const [analysisProgress, setAnalysisProgress] = useState<AnalysisProgressEvent | null>(null);
  const [busyPlan, setBusyPlan] = useState(false);
  const [busyStory, setBusyStory] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const activeWorkspace = workspaces.find((w) => w.id === activeWsId) || null;

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    setTimeout(() => setToast((prev) => (prev === msg ? null : prev)), 3500);
  }, []);

  const loadWorkspaceData = useCallback(async (wsId: string) => {
    try {
      const [evList, anal, pl] = await Promise.all([
        api.listEvidence(wsId),
        api.getAnalysis(wsId),
        api.getPlan(wsId),
      ]);
      setEvidence(evList);
      setAnalysis(anal);
      setPlan(pl);
      setStory(null);
      setSelectedMonth(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace data.");
    }
  }, []);

  const refreshWorkspaces = useCallback(async (preferredId?: string | null) => {
    const list = await api.listWorkspaces();
    setWorkspaces(list);
    if (list.length === 0) return null;
    const next =
      (preferredId && list.find((w) => w.id === preferredId)?.id) ||
      list[0].id;
    setActiveWsId(next);
    return next;
  }, []);

  const bootstrapSession = useCallback(async () => {
    setError(null);
    const token = getStoredToken();
    if (token) {
      try {
        const me = await api.me();
        setUser(me);
        const wsId = await refreshWorkspaces();
        if (wsId) await loadWorkspaceData(wsId);
        setAuthReady(true);
        return;
      } catch {
        setStoredToken(null);
      }
    }
    // Automatically start an isolated demo session on first load for zero-friction judging
    try {
      const auth = await api.startDemo();
      setStoredToken(auth.access_token);
      setUser(auth.user);
      const wsId = await refreshWorkspaces(auth.default_workspace_id);
      if (wsId) {
        await loadWorkspaceData(wsId);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not initialize session.");
    } finally {
      setAuthReady(true);
    }
  }, [loadWorkspaceData, refreshWorkspaces]);

  useEffect(() => {
    void bootstrapSession();
  }, [bootstrapSession]);

  const switchWorkspace = useCallback(
    async (wsId: string) => {
      if (wsId === activeWsId) return;
      setActiveWsId(wsId);
      await loadWorkspaceData(wsId);
    },
    [activeWsId, loadWorkspaceData]
  );

  const switchMode = useCallback(
    async (mode: "personal" | "team") => {
      const match = workspaces.find((w) => w.mode === mode);
      if (match) {
        await switchWorkspace(match.id);
        showToast(`Switched to ${mode === "team" ? "Team Engineering Retro" : "Personal"} 2026`);
        return;
      }
      if (!activeWsId) return;
      try {
        const ws = await api.seedDemo(activeWsId, mode);
        setWorkspaces((prev) => prev.map((w) => (w.id === ws.id ? ws : w)));
        await loadWorkspaceData(ws.id);
        showToast(`Seeded ${mode} 2026 demo year`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Mode switch failed.");
      }
    },
    [activeWsId, loadWorkspaceData, showToast, switchWorkspace, workspaces]
  );

  const runAnalysis = useCallback(
    async (force = false) => {
      if (!activeWsId) return;
      setAnalyzing(true);
      setError(null);
      setAnalysisProgress({ stage: "start", label: "Starting analysis pipeline...", pct: 8 });
      try {
        const res = await api.runAnalysisStream(activeWsId, force, (ev) => {
          setAnalysisProgress(ev);
        });
        setAnalysis(res);
        setActiveTab("reflections");
        await refreshWorkspaces(activeWsId);
        showToast(
          res.cached
            ? `Instant cache hit (${res.latency_ms}ms)`
            : `Analyzed with ${res.model_used} (${res.latency_ms}ms)`
        );
      } catch (err) {
        setError(err instanceof Error ? err.message : "Analysis failed.");
      } finally {
        setAnalyzing(false);
        setTimeout(() => setAnalysisProgress(null), 600);
      }
    },
    [activeWsId, refreshWorkspaces, showToast]
  );

  const handleChallenge = useCallback(
    async (
      insightId: string,
      action: "reframe" | "add_context" | "downgrade" | "dismiss",
      feedback: string
    ): Promise<ChallengeResponse | null> => {
      if (!activeWsId) return null;
      try {
        const res = await api.challengeInsight(activeWsId, insightId, action, feedback);
        setAnalysis((prev) =>
          prev
            ? {
                ...prev,
                insights: prev.insights.map((i) => (i.id === insightId ? res.insight : i)),
              }
            : prev
        );
        if (res.flagged_plan_count > 0) {
          const refreshedPlan = await api.getPlan(activeWsId);
          setPlan(refreshedPlan);
          showToast(
            `Insight updated · Flagged ${res.flagged_plan_count} linked plan item${res.flagged_plan_count > 1 ? "s" : ""} for review`
          );
        } else {
          showToast("Insight updated with your feedback");
        }
        return res;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to update insight.");
        return null;
      }
    },
    [activeWsId, showToast]
  );

  const handleGeneratePlan = useCallback(
    async (force = false) => {
      if (!activeWsId) return;
      setBusyPlan(true);
      setError(null);
      try {
        const res = await api.generatePlan(activeWsId, force);
        setPlan(res);
        showToast(res.cached ? `Loaded cached plan (${res.latency_ms}ms)` : "Year-ahead plan generated");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to generate plan.");
      } finally {
        setBusyPlan(false);
      }
    },
    [activeWsId, showToast]
  );

  const handleGenerateStory = useCallback(
    async (force = false) => {
      if (!activeWsId) return;
      setBusyStory(true);
      setError(null);
      try {
        const res = await api.generateStory(activeWsId, force);
        setStory(res);
        showToast(
          res.cached
            ? `Loaded cached story (${res.latency_ms}ms)`
            : `Privacy-verified story ready (${res.audit.leak_scan_status.toUpperCase()})`
        );
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to generate story.");
      } finally {
        setBusyStory(false);
      }
    },
    [activeWsId, showToast]
  );

  const handleAuthComplete = useCallback(
    async (token: string, nextUser: User, defaultWsId: string | null) => {
      setStoredToken(token);
      setUser(nextUser);
      const wsId = await refreshWorkspaces(defaultWsId);
      if (wsId) await loadWorkspaceData(wsId);
      showToast(`Signed in as ${nextUser.display_name}`);
    },
    [loadWorkspaceData, refreshWorkspaces, showToast]
  );

  const handleSignOut = useCallback(async () => {
    setStoredToken(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWsId(null);
    setEvidence([]);
    setAnalysis(null);
    setPlan(null);
    setStory(null);
    await bootstrapSession();
  }, [bootstrapSession]);

  return {
    user,
    authReady,
    workspaces,
    activeWorkspace,
    activeWsId,
    evidence,
    setEvidence,
    analysis,
    plan,
    story,
    activeTab,
    setActiveTab,
    selectedMonth,
    setSelectedMonth,
    drawerEvidenceIds,
    setDrawerEvidenceIds,
    analyzing,
    analysisProgress,
    busyPlan,
    busyStory,
    error,
    setError,
    toast,
    showToast,
    switchWorkspace,
    switchMode,
    runAnalysis,
    handleChallenge,
    handleGeneratePlan,
    handleGenerateStory,
    handleAuthComplete,
    handleSignOut,
    loadWorkspaceData,
    refreshWorkspaces,
  };
}
