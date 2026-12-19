"""Deterministic privacy gate, leak scanner, audit report, and story exporters."""

from __future__ import annotations

import html
import re
from typing import Any

_STOP_WORDS = {
    "about", "their", "there", "which", "would", "could", "after", "before",
    "really", "month", "today", "weeks", "still", "because", "project",
    "private", "notes", "entry", "during", "being", "where", "while", "should",
    "years", "year", "started", "plans", "review",
}


def filter_for_sharing(
    evidence: list[dict[str, Any]], insights: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], int]:
    """Deterministic hard privacy gate executed BEFORE any LLM story prompt.

    1. Strips every evidence atom where is_private == True.
    2. Excludes any insight that cites a private evidence atom or was dismissed.
    """
    private_evidence = [e for e in evidence if e.get("is_private")]
    private_ids = {e["id"] for e in private_evidence}
    public_evidence = [e for e in evidence if not e.get("is_private")]

    public_insights: list[dict[str, Any]] = []
    excluded_insights = 0
    for ins in insights:
        if ins.get("status") == "dismissed":
            continue
        cited = set(ins.get("evidence_ids") or [])
        if cited & private_ids:
            excluded_insights += 1
            continue
        public_insights.append(ins)

    return public_evidence, private_evidence, public_insights, excluded_insights


def scan_for_leaks(
    story_text: str, private_evidence: list[dict[str, Any]]
) -> list[str]:
    """Post-generation deterministic leak scan across generated story text.

    Flags overlap if a private item shares either:
    - an exact 3-word distinctive phrase, OR
    - 3+ distinctive 5+ letter words in the generated output.
    """
    if not private_evidence or not story_text:
        return []

    story_l = re.sub(r"\s+", " ", story_text.lower())
    warnings: list[str] = []

    for ev in private_evidence:
        ev_text_l = re.sub(r"\s+", " ", (ev.get("text") or "").lower())
        tokens = re.findall(r"[a-z0-9]{3,}", ev_text_l)

        # Check exact 3-word phrase match (excluding purely generic filler)
        phrase_hit = False
        for idx in range(max(0, len(tokens) - 2)):
            trigram = tokens[idx : idx + 3]
            if sum(1 for w in trigram if w not in _STOP_WORDS and len(w) >= 4) >= 2:
                phrase = " ".join(trigram)
                if phrase in story_l:
                    warnings.append(
                        f"Potential phrase leak from private entry on {ev.get('date')} ({ev.get('source_name')})."
                    )
                    phrase_hit = True
                    break
        if phrase_hit:
            continue

        # Check distinctive keyword cluster overlap
        distinctive = {
            w for w in re.findall(r"[a-z0-9]{5,}", ev_text_l) if w not in _STOP_WORDS
        }
        if len(distinctive) >= 3:
            hits = sum(1 for w in distinctive if re.search(rf"\b{re.escape(w)}\b", story_l))
            if hits >= 3:
                warnings.append(
                    f"Potential keyword overlap with private entry from {ev.get('date')} ({ev.get('source_name')})."
                )
    return warnings


def build_privacy_audit(
    total_evidence_count: int,
    public_evidence_count: int,
    private_evidence: list[dict[str, Any]],
    excluded_private_insights: int,
    leak_warnings: list[str],
) -> dict[str, Any]:
    """Build a structured, transparent privacy exclusion audit report."""
    excluded_sources = [
        {
            "source_name": e.get("source_name", "unknown"),
            "date": e.get("date", ""),
            "category": e.get("category"),
            "reason": "Marked private — stripped before LLM generation",
        }
        for e in private_evidence
    ]
    return {
        "total_evidence_scanned": total_evidence_count,
        "public_evidence_used": public_evidence_count,
        "excluded_private_evidence": len(private_evidence),
        "excluded_private_insights": excluded_private_insights,
        "excluded_sources": excluded_sources,
        "leak_scan_status": "warning" if leak_warnings else "clean",
        "leak_warnings": leak_warnings,
        "llm_storage_policy": "store=False (no server-side retention)",
    }


def render_story_html(title: str, subtitle: str, slides: list[dict[str, Any]]) -> str:
    """Export a clean, standalone, zero-dependency interactive HTML story deck."""
    theme_styles = {
        "ink": ("#0f172a", "#f8fafc", "#38bdf8"),
        "ember": ("#2b1414", "#fef2f2", "#fb923c"),
        "sage": ("#0f241e", "#f0fdf4", "#34d399"),
        "slate": ("#1e293b", "#f1f5f9", "#a78bfa"),
        "sand": ("#fefce8", "#1c1917", "#b45309"),
    }
    cards = []
    for s in slides:
        bg, fg, accent = theme_styles.get(s.get("theme", "ink"), theme_styles["ink"])
        stat_html = ""
        if s.get("stat_value"):
            stat_html = (
                f'<div class="stat"><div class="stat-val" style="color:{accent}">'
                f'{html.escape(str(s["stat_value"]))}</div>'
                f'<div class="stat-lbl">{html.escape(str(s.get("stat_label") or ""))}</div></div>'
            )
        cards.append(
            f"""
            <section class="slide" style="background:{bg};color:{fg}" aria-label="Slide {int(s.get('slide_number', 0))}">
              <div class="kicker" style="color:{accent}">{html.escape(s.get('kicker', ''))}</div>
              <h2>{html.escape(s.get('headline', ''))}</h2>
              <p>{html.escape(s.get('body', ''))}</p>
              {stat_html}
              <div class="num">{int(s.get('slide_number', 0)):02d}</div>
            </section>"""
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{html.escape(title)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #090d16; color: #f8fafc; padding: 48px 20px; }}
  header {{ max-width: 980px; margin: 0 auto 40px; text-align: center; }}
  header h1 {{ font-size: 2.3rem; letter-spacing: -0.025em; }}
  header p {{ margin-top: 10px; color: #94a3b8; font-size: 1.05rem; }}
  .grid {{ max-width: 980px; margin: 0 auto; display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 22px; }}
  .slide {{ border-radius: 22px; padding: 32px 28px; min-height: 290px; display: flex; flex-direction: column; justify-content: space-between; position: relative; border: 1px solid rgba(255,255,255,0.09); box-shadow: 0 20px 45px rgba(0,0,0,0.3); }}
  .kicker {{ text-transform: uppercase; font-size: 0.72rem; letter-spacing: 0.14em; font-weight: 700; margin-bottom: 14px; }}
  h2 {{ font-size: 1.48rem; line-height: 1.25; margin-bottom: 12px; }}
  p {{ font-size: 0.96rem; line-height: 1.58; opacity: 0.9; }}
  .stat {{ margin-top: 24px; }}
  .stat-val {{ font-size: 1.9rem; font-weight: 800; }}
  .stat-lbl {{ font-size: 0.76rem; opacity: 0.74; text-transform: uppercase; letter-spacing: 0.08em; }}
  .num {{ position: absolute; bottom: 18px; right: 22px; font-size: 0.75rem; opacity: 0.45; font-weight: 600; }}
  footer {{ max-width: 980px; margin: 40px auto 0; text-align: center; color: #64748b; font-size: 0.8rem; }}
</style>
</head>
<body>
  <header>
    <h1>{html.escape(title)}</h1>
    <p>{html.escape(subtitle)}</p>
  </header>
  <main class="grid">
    {"".join(cards)}
  </main>
  <footer>Generated with YearLens · Hard privacy gate excluded private entries before generation</footer>
</body>
</html>"""


def render_story_markdown(title: str, subtitle: str, slides: list[dict[str, Any]]) -> str:
    lines = [f"# {title}", f"*{subtitle}*", ""]
    for s in slides:
        lines.append(f"## {s.get('slide_number')}. {s.get('headline')}")
        lines.append(f"**{s.get('kicker')}**")
        lines.append("")
        lines.append(s.get("body", ""))
        if s.get("stat_value"):
            lines.append("")
            lines.append(f"> **{s['stat_value']}** — {s.get('stat_label', '')}")
        lines.append("")
    lines.append("---")
    lines.append("*Private entries were deterministically excluded before generating this story.*")
    return "\n".join(lines)
