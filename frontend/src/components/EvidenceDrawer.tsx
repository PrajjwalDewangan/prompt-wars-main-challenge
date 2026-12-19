import React, { useEffect, useRef } from "react";
import { Lock, X } from "lucide-react";
import { Evidence } from "../api/client";

interface EvidenceDrawerProps {
  evidenceIds: string[] | null;
  allEvidence: Evidence[];
  onClose: () => void;
}

export const EvidenceDrawer: React.FC<EvidenceDrawerProps> = ({
  evidenceIds,
  allEvidence,
  onClose,
}) => {
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!evidenceIds) return;
    closeBtnRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [evidenceIds, onClose]);

  if (!evidenceIds) return null;

  const lookup = new Map(allEvidence.map((e) => [e.id, e]));
  const items = evidenceIds.map((id) => lookup.get(id)).filter((e): e is Evidence => Boolean(e));

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-950/70 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-drawer-title"
      onClick={onClose}
    >
      <aside
        className="flex h-full w-full max-w-lg flex-col border-l border-slate-800 bg-slate-900 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div>
            <h2 id="evidence-drawer-title" className="text-base font-bold text-white">
              Cited Evidence Atoms ({items.length})
            </h2>
            <p className="text-xs text-slate-400">
              Exact source records backing this claim
            </p>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close evidence drawer"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {items.length === 0 ? (
            <p className="text-sm text-slate-400">
              No matching evidence records found for these citation IDs.
            </p>
          ) : (
            items.map((ev) => (
              <article
                key={ev.id}
                className="rounded-xl border border-slate-800 bg-slate-950/70 p-4"
              >
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="rounded bg-sky-500/15 px-2 py-0.5 font-mono font-semibold text-sky-300">
                    {ev.id}
                  </span>
                  <span className="text-slate-400">{ev.date}</span>
                  <span className="rounded-full bg-slate-800 px-2 py-0.5 uppercase tracking-wide text-slate-300">
                    {ev.source_type}
                  </span>
                  {ev.is_private && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/20 px-2 py-0.5 font-semibold text-rose-300">
                      <Lock className="h-3 w-3" aria-hidden="true" />
                      Private
                    </span>
                  )}
                </div>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-100">{ev.text}</p>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                  <span>Source: {ev.source_name}</span>
                  {ev.numeric_value !== null && (
                    <span className="font-mono text-amber-300">
                      {ev.numeric_value} {ev.unit || ""}
                    </span>
                  )}
                </div>
              </article>
            ))
          )}
        </div>
      </aside>
    </div>
  );
};
