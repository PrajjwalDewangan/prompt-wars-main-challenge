import React, { useState } from "react";
import { AlertTriangle, Loader2, Send, Sparkles } from "lucide-react";
import { api, AskResponse } from "../api/client";

interface AskTabProps {
  wsId: string;
  mode: "personal" | "team";
  onOpenCitations: (ids: string[]) => void;
}

interface QAEntry {
  question: string;
  result: AskResponse;
}

export const AskTab: React.FC<AskTabProps> = ({ wsId, mode, onOpenCitations }) => {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<QAEntry[]>([]);

  const suggestions =
    mode === "team"
      ? [
          "Which months drained the team most, and why?",
          "What changed after we moved to async RFCs?",
          "Where are the gaps or blind spots in our retro logs?",
        ]
      : [
          "Which months drained me most, and why?",
          "What was my biggest turning point this year?",
          "How did my spending behave during stressful sprints?",
        ];

  const ask = async (qText: string) => {
    const clean = qText.trim();
    if (!clean || loading) return;
    setLoading(true);
    setError(null);
    setQuestion("");
    try {
      const res = await api.ask(wsId, clean);
      setHistory((prev) => [{ question: clean, result: res }, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to answer question.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-sky-400" aria-hidden="true" />
          <h2 className="text-base font-bold text-white">Ask Anything About Your Year</h2>
        </div>
        <p className="mt-1 text-xs text-slate-400">
          Answers are grounded strictly in your uploaded evidence atoms with clickable inline citations.
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void ask(question);
          }}
          className="mt-4 flex gap-2"
        >
          <input
            type="text"
            aria-label="Ask a question about your year"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. Which months drained me most, and why?"
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:border-sky-500"
          />
          <button
            type="submit"
            disabled={loading || question.trim().length < 2}
            className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-5 py-2.5 text-sm font-bold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            Ask
          </button>
        </form>

        <div className="mt-3 flex flex-wrap gap-2">
          {suggestions.map((s) => (
            <button
              key={s}
              type="button"
              disabled={loading}
              onClick={() => void ask(s)}
              className="rounded-full border border-slate-700 bg-slate-950 px-3 py-1 text-[11px] font-medium text-slate-300 transition hover:border-sky-500/60 hover:text-white"
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {loading && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center gap-3 rounded-2xl border border-sky-500/30 bg-sky-950/20 px-5 py-4 text-sm text-sky-200"
        >
          <Loader2 className="h-4 w-4 animate-spin text-sky-400" aria-hidden="true" />
          Searching relevant evidence atoms and synthesizing grounded answer...
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-2xl border border-rose-500/40 bg-rose-950/40 px-5 py-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="space-y-4">
        {history.map((item, idx) => (
          <article key={idx} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-white">{item.question}</h3>
              <div className="flex items-center gap-2 text-[10px]">
                <span className="rounded-full border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-slate-300">
                  {item.result.model_used} · {item.result.latency_ms}ms
                </span>
                <span className="rounded-full border border-sky-500/30 bg-sky-500/15 px-2 py-0.5 font-bold uppercase text-sky-300">
                  {item.result.confidence}
                </span>
              </div>
            </div>

            <p className="mt-3 text-sm leading-relaxed text-slate-200">{item.result.answer}</p>

            {item.result.caveat && (
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-950/20 px-3 py-2 text-xs text-amber-200">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{item.result.caveat}</span>
              </div>
            )}

            {item.result.evidence_ids.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-semibold text-slate-400">Citations:</span>
                {item.result.evidence_ids.map((id) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onOpenCitations([id])}
                    className="rounded bg-sky-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-sky-300 transition hover:bg-sky-500/30"
                  >
                    {id}
                  </button>
                ))}
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
};
