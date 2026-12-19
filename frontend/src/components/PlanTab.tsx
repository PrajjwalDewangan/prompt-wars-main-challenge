import React from "react";
import { AlertTriangle, Ban, CheckCircle2, Compass, FlaskConical, RefreshCw } from "lucide-react";
import { PlanItem, PlanResponse } from "../api/client";

interface PlanTabProps {
  plan: PlanResponse | null;
  busy: boolean;
  onGenerate: (force?: boolean) => void;
}

const KIND_STYLE: Record<PlanItem["kind"], { label: string; icon: React.ReactNode; tone: string }> = {
  commitment: {
    label: "Commitment",
    icon: <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />,
    tone: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  },
  stop_doing: {
    label: "Stop Doing",
    icon: <Ban className="h-3.5 w-3.5" aria-hidden="true" />,
    tone: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  },
  experiment: {
    label: "Experiment",
    icon: <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />,
    tone: "border-violet-500/30 bg-violet-500/10 text-violet-300",
  },
};

export const PlanTab: React.FC<PlanTabProps> = ({ plan, busy, onGenerate }) => {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 px-5 py-4">
        <div>
          <h2 className="text-base font-bold text-white">Realistic Year-Ahead Plan</h2>
          <p className="text-xs text-slate-400">
            Commitments, stop-doing rules, and experiments tied directly to insights & risks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => onGenerate(false)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-60"
          >
            <Compass className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Building..." : plan ? "Load Plan (Cached)" : "Build Year-Ahead Plan"}
          </button>
          {plan && (
            <button
              type="button"
              disabled={busy}
              onClick={() => onGenerate(true)}
              aria-label="Regenerate fresh plan"
              title="Regenerate fresh plan"
              className="rounded-xl border border-slate-700 bg-slate-950 p-2 text-slate-300 hover:text-white disabled:opacity-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {!plan ? (
        <div className="rounded-2xl border border-dashed border-slate-700 bg-slate-900/40 p-10 text-center">
          <Compass className="mx-auto h-8 w-8 text-emerald-400" aria-hidden="true" />
          <h3 className="mt-3 text-base font-bold text-white">No plan generated yet</h3>
          <p className="mt-1 text-sm text-slate-400">
            Convert your patterns, turning points, and blind spots into an actionable roadmap.
          </p>
        </div>
      ) : (
        <>
          <div className="rounded-2xl border border-emerald-500/25 bg-emerald-950/20 p-4 text-sm text-emerald-100">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">
                Strategy Summary
              </span>
              <span className="font-mono text-[10px] text-emerald-300/80">
                {plan.model_used} {plan.cached ? "· CACHED" : ""} · {plan.latency_ms}ms
              </span>
            </div>
            <p className="mt-1">{plan.summary}</p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {plan.items.map((item) => {
              const meta = KIND_STYLE[item.kind];
              return (
                <article
                  key={item.id}
                  className={`flex flex-col justify-between rounded-2xl border p-5 ${
                    item.needs_review
                      ? "border-amber-500/60 bg-amber-950/20"
                      : "border-slate-800 bg-slate-900/75"
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${meta.tone}`}>
                        {meta.icon}
                        {meta.label}
                      </span>
                      <span className="text-[10px] font-semibold text-slate-400">{item.cadence}</span>
                    </div>

                    {item.needs_review && (
                      <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-500/40 bg-amber-500/15 p-2.5 text-[11px] text-amber-200">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>
                          <strong>Flagged by Challenge:</strong> {item.flagged_reason || "Review after insight update."}
                        </span>
                      </div>
                    )}

                    <h3 className="mt-3 text-base font-bold text-white">{item.title}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-200">{item.action}</p>

                    <div className="mt-3 space-y-2 text-[11px]">
                      <div className="rounded-lg bg-slate-950/70 p-2.5">
                        <span className="font-bold text-sky-300">Why this year:</span>{" "}
                        <span className="text-slate-300">{item.why_from_this_year}</span>
                      </div>
                      <div className="rounded-lg bg-slate-950/70 p-2.5">
                        <span className="font-bold text-emerald-300">First step:</span>{" "}
                        <span className="text-slate-300">{item.first_step}</span>
                      </div>
                      <div className="rounded-lg bg-slate-950/70 p-2.5">
                        <span className="font-bold text-rose-300">Risk to watch:</span>{" "}
                        <span className="text-slate-300">{item.risk_to_watch}</span>
                      </div>
                    </div>
                  </div>

                  {item.linked_insight_ids.length > 0 && (
                    <div className="mt-3 border-t border-slate-800 pt-2.5 text-[10px] font-mono text-slate-400">
                      Linked insights: {item.linked_insight_ids.join(", ")}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
};
