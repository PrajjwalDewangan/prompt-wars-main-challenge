import React, { useState } from "react";
import {
  AlertTriangle,
  Download,
  FileCode2,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { StoryResponse } from "../api/client";
import { StoryDeckModal } from "./StoryDeckModal";

interface StoryTabProps {
  story: StoryResponse | null;
  busy: boolean;
  onGenerate: (force?: boolean) => void;
}

function downloadFile(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export const StoryTab: React.FC<StoryTabProps> = ({ story, busy, onGenerate }) => {
  const [deckOpen, setDeckOpen] = useState(false);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 px-5 py-4">
        <div>
          <h2 className="text-base font-bold text-white">Shareable Year-in-Review Story</h2>
          <p className="text-xs text-slate-400">
            Hard deterministic privacy gate strips private items BEFORE generation + post-generation leak scan.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => onGenerate(false)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Generating..." : story ? "Load Story" : "Generate Story"}
          </button>
          {story && (
            <>
              <button
                type="button"
                onClick={() => setDeckOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-500 px-4 py-2 text-xs font-bold text-white transition hover:bg-indigo-400"
              >
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                Present Full-Screen
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => onGenerate(true)}
                aria-label="Regenerate fresh story"
                className="rounded-xl border border-slate-700 bg-slate-950 p-2 text-slate-300 hover:text-white"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
            </>
          )}
        </div>
      </div>

      {!story ? (
        <div className="rounded-2xl border border-dashed border-slate-700 bg-slate-900/40 p-10 text-center">
          <ShieldCheck className="mx-auto h-8 w-8 text-emerald-400" aria-hidden="true" />
          <h3 className="mt-3 text-base font-bold text-white">Privacy-Safe Story Not Generated Yet</h3>
          <p className="mt-1 text-sm text-slate-400">
            Generate your interactive presentation deck, privacy exclusion audit report, and HTML/Markdown downloads.
          </p>
        </div>
      ) : (
        <>
          {/* Privacy Exclusion Audit Report */}
          <section
            aria-label="Privacy exclusion audit report"
            className={`rounded-2xl border p-5 ${
              story.audit.leak_scan_status === "clean"
                ? "border-emerald-500/35 bg-emerald-950/20"
                : "border-rose-500/50 bg-rose-950/30"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {story.audit.leak_scan_status === "clean" ? (
                  <ShieldCheck className="h-5 w-5 text-emerald-400" aria-hidden="true" />
                ) : (
                  <AlertTriangle className="h-5 w-5 text-rose-400" aria-hidden="true" />
                )}
                <div>
                  <h3 className="text-sm font-bold text-white">
                    Privacy Exclusion Audit — {story.audit.leak_scan_status === "clean" ? "VERIFIED CLEAN" : "LEAK WARNING"}
                  </h3>
                  <p className="text-[11px] text-slate-300">
                    Policy: <code>{story.audit.llm_storage_policy}</code>
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => downloadFile(story.html_export, "yearlens-story.html", "text/html")}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-600 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <FileCode2 className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
                  Download HTML
                </button>
                <button
                  type="button"
                  onClick={() => downloadFile(story.markdown_export, "yearlens-story.md", "text/markdown")}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-600 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <Download className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                  Download Markdown
                </button>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-slate-950/60 p-3">
                <div className="text-lg font-extrabold text-white">{story.audit.total_evidence_scanned}</div>
                <div className="text-[10px] uppercase tracking-wider text-slate-400">Scanned</div>
              </div>
              <div className="rounded-xl bg-slate-950/60 p-3">
                <div className="text-lg font-extrabold text-sky-300">{story.audit.public_evidence_used}</div>
                <div className="text-[10px] uppercase tracking-wider text-slate-400">Public Used</div>
              </div>
              <div className="rounded-xl bg-slate-950/60 p-3">
                <div className="text-lg font-extrabold text-rose-300">{story.audit.excluded_private_evidence}</div>
                <div className="text-[10px] uppercase tracking-wider text-slate-400">Private Stripped</div>
              </div>
              <div className="rounded-xl bg-slate-950/60 p-3">
                <div className="text-lg font-extrabold text-amber-300">{story.audit.excluded_private_insights}</div>
                <div className="text-[10px] uppercase tracking-wider text-slate-400">Insights Blocked</div>
              </div>
            </div>

            {story.audit.excluded_sources.length > 0 && (
              <div className="mt-3 text-[11px] text-slate-300">
                <span className="font-semibold text-rose-300">Excluded before LLM call:</span>{" "}
                {story.audit.excluded_sources.map((s, i) => (
                  <span key={i} className="mr-2 inline-block rounded bg-slate-950/70 px-2 py-0.5 font-mono text-[10px]">
                    {s.source_name} ({s.date})
                  </span>
                ))}
              </div>
            )}
          </section>

          {/* Slide Preview Grid */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {story.slides.map((s) => (
              <button
                key={s.slide_number}
                type="button"
                onClick={() => setDeckOpen(true)}
                className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-slate-900/80 p-5 text-left transition hover:border-sky-500/60"
              >
                <div>
                  <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-widest text-sky-400">
                    <span>{s.kicker}</span>
                    <span className="text-slate-400">0{s.slide_number}</span>
                  </div>
                  <h3 className="mt-2.5 text-base font-bold text-white">{s.headline}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-slate-300">{s.body}</p>
                </div>
                {s.stat_value && (
                  <div className="mt-4 border-t border-slate-800 pt-3">
                    <div className="text-xl font-black text-emerald-300">{s.stat_value}</div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">{s.stat_label}</div>
                  </div>
                )}
              </button>
            ))}
          </div>

          <StoryDeckModal
            open={deckOpen}
            title={story.title}
            subtitle={story.subtitle}
            slides={story.slides}
            onClose={() => setDeckOpen(false)}
          />
        </>
      )}
    </div>
  );
};
