import React, { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, ShieldCheck, X } from "lucide-react";
import { StorySlide } from "../api/client";

interface StoryDeckModalProps {
  open: boolean;
  title: string;
  subtitle: string;
  slides: StorySlide[];
  onClose: () => void;
}

const THEME_CLASSES: Record<StorySlide["theme"], { bg: string; accent: string; text: string }> = {
  ink: {
    bg: "from-slate-950 via-slate-900 to-sky-950",
    accent: "text-sky-400",
    text: "text-slate-100",
  },
  ember: {
    bg: "from-stone-950 via-rose-950/80 to-orange-950/70",
    accent: "text-orange-400",
    text: "text-rose-50",
  },
  sage: {
    bg: "from-slate-950 via-emerald-950/80 to-teal-950/70",
    accent: "text-emerald-400",
    text: "text-emerald-50",
  },
  slate: {
    bg: "from-slate-950 via-indigo-950/75 to-slate-900",
    accent: "text-indigo-300",
    text: "text-slate-100",
  },
  sand: {
    bg: "from-amber-50 via-stone-100 to-amber-100",
    accent: "text-amber-700",
    text: "text-stone-900",
  },
};

export const StoryDeckModal: React.FC<StoryDeckModalProps> = ({
  open,
  title,
  subtitle,
  slides,
  onClose,
}) => {
  const [index, setIndex] = useState(0);
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) {
      setIndex(0);
      closeBtnRef.current?.focus();
    }
  }, [open, slides.length]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight") setIndex((i) => Math.min(slides.length - 1, i + 1));
      if (e.key === "ArrowLeft") setIndex((i) => Math.max(0, i - 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose, slides.length]);

  if (!open || slides.length === 0) return null;

  const slide = slides[index];
  const theme = THEME_CLASSES[slide.theme] || THEME_CLASSES.ink;
  const pct = Math.round(((index + 1) / slides.length) * 100);

  return (
    <div
      className={`fixed inset-0 z-50 flex flex-col bg-gradient-to-br ${theme.bg} transition-colors duration-300`}
      role="dialog"
      aria-modal="true"
      aria-label={`Presentation deck: ${title}`}
    >
      {/* Top progress bar */}
      <div className="h-1.5 w-full bg-black/20">
        <div
          className="h-full bg-sky-400 transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>

      {/* Top chrome */}
      <div className="flex items-center justify-between px-6 py-4">
        <div className="flex items-center gap-2.5 text-xs font-semibold opacity-80">
          <ShieldCheck className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          <span className={theme.text}>{title}</span>
          <span className={`hidden sm:inline ${theme.text} opacity-60`}>· {subtitle}</span>
        </div>
        <button
          ref={closeBtnRef}
          type="button"
          onClick={onClose}
          aria-label="Exit story deck"
          className={`rounded-xl border border-current/20 p-2 ${theme.text} hover:bg-black/15`}
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Slide Stage */}
      <div className="flex flex-1 items-center justify-center px-6 py-8">
        <div
          key={slide.slide_number}
          className={`animate-slide-in w-full max-w-3xl text-center ${theme.text}`}
          aria-live="polite"
        >
          <div className={`text-xs font-bold uppercase tracking-[0.22em] ${theme.accent}`}>
            {slide.kicker}
          </div>
          <h2 className="mt-4 text-3xl font-extrabold leading-tight tracking-tight sm:text-5xl">
            {slide.headline}
          </h2>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed opacity-85 sm:text-xl">
            {slide.body}
          </p>
          {slide.stat_value && (
            <div className="mt-10 inline-flex flex-col items-center rounded-2xl border border-current/15 bg-black/10 px-8 py-5 backdrop-blur-sm">
              <div className={`text-4xl font-black sm:text-5xl ${theme.accent}`}>
                {slide.stat_value}
              </div>
              {slide.stat_label && (
                <div className="mt-1 text-xs font-semibold uppercase tracking-widest opacity-70">
                  {slide.stat_label}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Navigation bar */}
      <div className={`flex items-center justify-between px-6 py-5 ${theme.text}`}>
        <div className="text-xs font-medium opacity-70">
          Slide {index + 1} of {slides.length} · Use ← / → arrow keys · Esc to exit
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setIndex((i) => Math.max(0, i - 1))}
            disabled={index === 0}
            aria-label="Previous slide"
            className="inline-flex items-center gap-1 rounded-xl border border-current/25 px-4 py-2 text-sm font-semibold disabled:opacity-35"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            Prev
          </button>
          <button
            type="button"
            onClick={() => setIndex((i) => Math.min(slides.length - 1, i + 1))}
            disabled={index === slides.length - 1}
            aria-label="Next slide"
            className="inline-flex items-center gap-1 rounded-xl bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-35"
          >
            Next
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
};
