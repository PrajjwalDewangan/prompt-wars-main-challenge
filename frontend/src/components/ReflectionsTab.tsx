import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  EyeOff,
  GitBranch,
  MessageSquarePlus,
  RefreshCw,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { AnalysisResponse, ChallengeResponse, Insight } from "../api/client";
import { AnalyticsCharts } from "./AnalyticsCharts";

interface ReflectionsTabProps {
  analysis: AnalysisResponse | null;
  analyzing: boolean;
  selectedMonth: string | null;
  onSelectMonth: (month: string | null) => void;
  onRunAnalysis: (force?: boolean) => void;
  onOpenCitations: (ids: string[]) => void;
  onChallenge: (
    insightId: string,
    action: "reframe" | "add_context" | "downgrade" | "dismiss",
    feedback: string
  ) => Promise<ChallengeResponse | null>;
}

const KIND_META: Record<Insight["kind"], { label: string; icon: React.ReactNode; tone: string }> = {
  pattern: {
    label: "Pattern",
    icon: <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />,
    tone: "border-sky-500/30 bg-sky-500/10 text-sky-300",
  },
  turning_point: {
    label: "Turning Point",
    icon: <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />,
    tone: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  },
  blind_spot: {
    label: "Blind Spot",
    icon: <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />,
    tone: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  },
};

const CONF_BADGE: Record<Insight["confidence"], string> = {
  high: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  medium: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  thin: "bg-amber-500/15 text-amber-300 border-amber-500/40",
};

export const ReflectionsTab: React.FC<ReflectionsTabProps> = ({
  analysis,
  analyzing,
  selectedMonth,
  onSelectMonth,
  onRunAnalysis,
  onOpenCitations,
  onChallenge,
}) => {
  const [challenging, setChallenging] = useState<Insight | null>(null);
  const [action, setAction] = useState<"reframe" | "add_context" | "downgrade" | "dismiss">("reframe");
  const [feedback, setFeedback] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [lastDiff, setLastDiff] = useState<ChallengeResponse | null>(null);

  const insights = (analysis?.insights || []).filter((ins) => {
    if (!selectedMonth) return true;
    return ins.months_affected.includes(selectedMonth);
  });

  const submitChallenge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challenging || !feedback.trim()) return;
    setSubmitting(true);
    const res = await onChallenge(challenging.id, action, feedback.trim());
    setSubmitting(false);
    if (res) {
      setLastDiff(res);
      setChallenging(null);
      setFeedback("");
    }
  };

  return (
    <div className="space-y-6">
      {/* Top action strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 px-5 py-4">
        <div>
          <h2 className="text-base font-bold text-white">Year-in-Review Insights</h2>
          <p className="text-xs text-slate-400">
            Every claim cites exact validated <code>ev_xxxxxxxx</code> IDs and calls out thin evidence honestly.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={analyzing}
            onClick={() => onRunAnalysis(false)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            {analyzing ? "Analyzing..." : analysis?.insights?.length ? "Analyze (Cached)" : "Run Analysis"}
          </button>
          {analysis?.insights?.length ? (
            <button
              type="button"
              disabled={analyzing}
              onClick={() => onRunAnalysis(true)}
              aria-label="Force fresh analysis ignoring cache"
              title="Re-run fresh (bypass cache)"
              className="rounded-xl border border-slate-700 bg-slate-950 p-2 text-slate-300 transition hover:border-slate-500 hover:text-white disabled:opacity-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          ) : null}
        </div>
      </div>

      {/* Interactive Recharts Analytics */}
      {analysis && (
        <AnalyticsCharts
          stats={analysis.monthly_stats}
          breakdown={analysis.category_breakdown || []}
          selectedMonth={selectedMonth}
          onSelectMonth={onSelectMonth}
        />
      )}

      {/* Before vs After Diff Banner after Challenge */}
      {lastDiff && (
        <section
          aria-live="polite"
          aria-label="Insight update diff"
          className="rounded-2xl border border-indigo-500/40 bg-indigo-950/25 p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-indigo-200">
              Cascading Challenge Diff Applied
              {lastDiff.flagged_plan_count > 0 && (
                <span className="ml-2 rounded-full bg-amber-500/20 px-2 py-0.5 text-[11px] font-bold text-amber-300">
                  {lastDiff.flagged_plan_count} plan {lastDiff.flagged_plan_count === 1 ? "item" : "items"} flagged for review
                </span>
              )}
            </h3>
            <button
              type="button"
              onClick={() => setLastDiff(null)}
              className="text-xs text-slate-400 hover:text-white"
            >
              Dismiss
            </button>
          </div>
          <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-rose-500/25 bg-rose-950/20 p-3">
              <div className="text-[10px] font-bold uppercase tracking-wider text-rose-300">Before</div>
              <div className="mt-1 text-xs font-semibold text-slate-300 line-through">{lastDiff.before.claim}</div>
              <div className="mt-1 text-[11px] text-slate-400">Confidence: {lastDiff.before.confidence}</div>
            </div>
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-3">
              <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-300">After</div>
              <div className="mt-1 text-xs font-semibold text-emerald-100">{lastDiff.after.claim}</div>
              <div className="mt-1 text-[11px] text-emerald-300/80">Confidence: {lastDiff.after.confidence}</div>
            </div>
          </div>
        </section>
      )}

      {/* Insight Cards */}
      {!analysis?.insights?.length ? (
        <div className="rounded-2xl border border-dashed border-slate-700 bg-slate-900/40 p-10 text-center">
          <Sparkles className="mx-auto h-8 w-8 text-sky-400" aria-hidden="true" />
          <h3 className="mt-3 text-base font-bold text-white">No insights generated yet</h3>
          <p className="mt-1 text-sm text-slate-400">
            Click <strong>Run Analysis</strong> to uncover patterns, turning points, and blind spots across your year.
          </p>
        </div>
      ) : insights.length === 0 ? (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-sm text-slate-400">
          No insights directly linked to {selectedMonth}. Try clearing the month filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {insights.map((ins) => {
            const meta = KIND_META[ins.kind];
            return (
              <article
                key={ins.id}
                className={`flex flex-col justify-between rounded-2xl border p-5 transition ${
                  ins.status === "dismissed"
                    ? "border-slate-800 bg-slate-950/50 opacity-55"
                    : "border-slate-800 bg-slate-900/75 hover:border-slate-600"
                }`}
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${meta.tone}`}>
                      {meta.icon}
                      {meta.label}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {ins.status === "updated" && (
                        <span className="rounded-full bg-indigo-500/20 px-2 py-0.5 text-[10px] font-bold text-indigo-300">
                          USER UPDATED
                        </span>
                      )}
                      <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${CONF_BADGE[ins.confidence]}`}>
                        {ins.confidence}
                      </span>
                    </div>
                  </div>

                  <h3 className="mt-3 text-base font-bold text-white">{ins.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-200">{ins.claim}</p>
                  <p className="mt-2 text-xs leading-relaxed text-slate-400">{ins.why}</p>

                  {ins.thin_evidence_reason && (
                    <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-950/25 p-2.5 text-[11px] text-amber-200">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{ins.thin_evidence_reason}</span>
                    </div>
                  )}

                  {ins.user_override && (
                    <div className="mt-3 rounded-xl border border-indigo-500/25 bg-indigo-950/20 p-2.5 text-[11px] text-indigo-200">
                      <strong>Your note:</strong> {ins.user_override}
                    </div>
                  )}
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-3">
                  <div className="flex flex-wrap gap-1.5">
                    {ins.evidence_ids.length > 0 ? (
                      <button
                        type="button"
                        onClick={() => onOpenCitations(ins.evidence_ids)}
                        className="inline-flex items-center gap-1 rounded-lg bg-sky-500/15 px-2.5 py-1 text-[11px] font-mono font-semibold text-sky-300 transition hover:bg-sky-500/25"
                      >
                        {ins.evidence_ids.length} citation{ins.evidence_ids.length > 1 ? "s" : ""}
                        <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </button>
                    ) : (
                      <span className="text-[11px] text-slate-400">No citations linked</span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setChallenging(ins);
                      setAction("reframe");
                      setFeedback("");
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-[11px] font-semibold text-slate-200 transition hover:border-indigo-400 hover:text-white"
                  >
                    <MessageSquarePlus className="h-3 w-3" aria-hidden="true" />
                    Challenge
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Challenge Modal */}
      {challenging && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="challenge-modal-title"
        >
          <form
            onSubmit={submitChallenge}
            className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl space-y-4"
          >
            <div>
              <h2 id="challenge-modal-title" className="text-base font-bold text-white">
                Challenge or Reshape Insight
              </h2>
              <p className="mt-1 text-xs text-slate-400">{challenging.title}</p>
            </div>

            <div>
              <label htmlFor="challenge-action" className="block text-xs font-semibold text-slate-300">
                Action
              </label>
              <select
                id="challenge-action"
                value={action}
                onChange={(e) => setAction(e.target.value as typeof action)}
                className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
              >
                <option value="reframe">Reframe conclusion</option>
                <option value="add_context">Add missing context</option>
                <option value="downgrade">Downgrade confidence to thin</option>
                <option value="dismiss">Dismiss insight</option>
              </select>
            </div>

            <div>
              <label htmlFor="challenge-feedback" className="block text-xs font-semibold text-slate-300">
                Your correction / lived context
              </label>
              <textarea
                id="challenge-feedback"
                required
                minLength={3}
                rows={3}
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                placeholder="e.g. March meetings felt heavy mostly because two teammates were on leave, not normal sprint bloat."
                className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 p-3 text-xs text-white placeholder-slate-500"
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setChallenging(null)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || feedback.trim().length < 3}
                className="rounded-xl bg-indigo-500 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-400 disabled:opacity-50"
              >
                {submitting ? "Updating..." : "Apply & Show Diff"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
