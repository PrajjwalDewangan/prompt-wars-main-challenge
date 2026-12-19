"""Multi-format ingestion parsers: CSV (with custom mapping), ICS, Markdown/TXT."""

from __future__ import annotations

import csv
import io
import os
import re
from datetime import datetime
from typing import Any, Optional

from icalendar import Calendar

from ..config import MAX_CSV_ROWS, MAX_ICS_EVENTS
from ..db import new_id

DATE_PATTERNS = [
    re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b"),
    re.compile(r"\b(20\d{2}-\d{2})\b"),
    re.compile(r"\b(20\d{2}/\d{2}/\d{2})\b"),
]

MONTH_NAMES = {
    "jan": "01", "january": "01",
    "feb": "02", "february": "02",
    "mar": "03", "march": "03",
    "apr": "04", "april": "04",
    "may": "05",
    "jun": "06", "june": "06",
    "jul": "07", "july": "07",
    "aug": "08", "august": "08",
    "sep": "09", "sept": "09", "september": "09",
    "oct": "10", "october": "10",
    "nov": "11", "november": "11",
    "dec": "12", "december": "12",
}


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal paths and unsafe characters."""
    base = os.path.basename(filename or "upload.txt")
    clean = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip()
    return clean[:120] or "upload.txt"


def normalize_date(raw: Optional[str], fallback_year: int = 2026) -> tuple[str, str]:
    """Return (YYYY-MM-DD, YYYY-MM)."""
    if not raw:
        return f"{fallback_year}-01-01", f"{fallback_year}-01"
    s = str(raw).strip()

    for pat in DATE_PATTERNS:
        m = pat.search(s)
        if m:
            found = m.group(1).replace("/", "-")
            if len(found) == 7:
                return f"{found}-01", found
            return found, found[:7]

    m_named = re.search(
        r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec|"
        r"january|february|march|april|june|july|august|september|october|november|december)"
        r"\s+(\d{1,2})(?:,?\s*(20\d{2}))?\b",
        s,
        re.IGNORECASE,
    )
    if m_named:
        mm = MONTH_NAMES[m_named.group(1).lower()]
        dd = f"{int(m_named.group(2)):02d}"
        yy = m_named.group(3) or str(fallback_year)
        return f"{yy}-{mm}-{dd}", f"{yy}-{mm}"

    for fmt in ("%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y", "%Y%m%d"):
        try:
            dt = datetime.strptime(s[:10], fmt)
            return dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m")
        except ValueError:
            pass

    return f"{fallback_year}-01-01", f"{fallback_year}-01"


def infer_source_type(filename: str, headers: list[str] | None = None) -> str:
    name = filename.lower()
    joined = " ".join(h.lower() for h in (headers or []))
    if name.endswith(".ics") or "meeting" in name or "calendar" in name or "duration" in joined:
        return "calendar"
    if any(k in name or k in joined for k in ("expense", "spend", "amount", "cost", "budget", "transaction", "inr", "usd", "price")):
        return "expense"
    if any(k in name for k in ("retro", "retrospective")):
        return "retro"
    if any(k in name for k in ("project", "log", "sprint", "ticket")):
        return "project"
    return "journal"


def _pick_column(headers: list[str], candidates: tuple[str, ...]) -> Optional[str]:
    lower_map = {h.lower().strip(): h for h in headers}
    for c in candidates:
        if c in lower_map:
            return lower_map[c]
    for h in headers:
        hl = h.lower()
        if any(c in hl for c in candidates):
            return h
    return None


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("$", "").replace("₹", "").replace("€", "")
    try:
        return float(s)
    except ValueError:
        return None


def extract_csv_preview(raw: bytes, max_sample_rows: int = 3) -> tuple[list[str], list[dict[str, str]], int]:
    """Extract headers, sample rows, and estimated row count for schema mapping."""
    text = raw.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    headers = [h.strip() for h in (reader.fieldnames or []) if h and h.strip()]
    if not headers:
        return [], [], 0

    sample_rows: list[dict[str, str]] = []
    total = 0
    for row in reader:
        total += 1
        if len(sample_rows) < max_sample_rows:
            sample_rows.append({h: str(row.get(h) or "")[:120] for h in headers})
    return headers, sample_rows, total


def heuristic_csv_mapping(filename: str, headers: list[str]) -> dict[str, Any]:
    """Fast deterministic CSV column detector (fallback when Gemini key unset)."""
    date_col = _pick_column(headers, ("date", "day", "timestamp", "when", "start", "month", "created", "dt"))
    text_col = _pick_column(
        headers,
        ("description", "note", "notes", "title", "summary", "event", "entry", "item", "task", "comment", "merchant", "what", "details", "activity", "label"),
    )
    num_col = _pick_column(
        headers,
        ("amount", "hours", "duration", "duration_hours", "cost", "value", "minutes", "spend", "price", "score", "hrs", "total", "qty", "fee"),
    )
    cat_col = _pick_column(headers, ("category", "type", "tag", "project", "team", "mood", "bucket", "group", "dept"))
    priv_col = _pick_column(headers, ("private", "is_private", "confidential", "secret", "visibility"))
    source_type = infer_source_type(filename, headers)

    unit = None
    if num_col:
        nl = num_col.lower()
        if "min" in nl:
            unit = "min"
        elif "hour" in nl or "hr" in nl or "duration" in nl:
            unit = "hrs"
        elif any(k in nl for k in ("amount", "cost", "spend", "price", "fee", "total")):
            unit = "currency"

    matched = sum(1 for c in (date_col, text_col, num_col) if c)
    confidence = "high" if matched >= 3 else ("medium" if matched >= 2 else "thin")
    return {
        "date_col": date_col,
        "text_col": text_col,
        "numeric_col": num_col,
        "category_col": cat_col,
        "private_col": priv_col,
        "source_type": source_type,
        "unit": unit,
        "confidence": confidence,
        "reasoning": f"Matched {matched}/3 core columns heuristically from headers.",
        "mode": "heuristic",
    }


def parse_csv_bytes(
    workspace_id: str,
    filename: str,
    raw: bytes,
    fallback_year: int = 2026,
    explicit_mapping: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    text = raw.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    if not headers:
        return []

    mapping = explicit_mapping or heuristic_csv_mapping(filename, headers)
    source_type = mapping.get("source_type") or infer_source_type(filename, headers)
    date_col = mapping.get("date_col")
    text_col = mapping.get("text_col")
    num_col = mapping.get("numeric_col")
    cat_col = mapping.get("category_col")
    priv_col = mapping.get("private_col")
    mapped_unit = mapping.get("unit")

    safe_name = sanitize_filename(filename)
    atoms: list[dict[str, Any]] = []
    for idx, row in enumerate(reader):
        if idx >= MAX_CSV_ROWS:
            break
        raw_date = row.get(date_col) if date_col else ""
        norm_date, month = normalize_date(raw_date, fallback_year=fallback_year)

        num_val = _to_float(row.get(num_col)) if num_col else None
        unit = mapped_unit
        if num_col:
            nl = num_col.lower()
            if (unit == "min" or "min" in nl) and num_val is not None:
                num_val = round(num_val / 60.0, 2)
                unit = "hrs"
            elif not unit:
                if "hour" in nl or "hr" in nl or "duration" in nl:
                    unit = "hrs"
                elif any(k in nl for k in ("amount", "cost", "spend", "price", "fee")):
                    unit = "currency"

        category = str(row.get(cat_col) or "").strip() if cat_col else None
        main_text = str(row.get(text_col) or "").strip() if text_col else ""
        if not main_text:
            parts = [f"{k}: {v}" for k, v in row.items() if v and str(v).strip()]
            main_text = " | ".join(parts)
        if not main_text:
            continue

        if source_type == "expense" and num_val is not None:
            summary_text = f"{main_text} (${num_val:,.0f})" + (f" [{category}]" if category else "")
        elif source_type == "calendar" and num_val is not None:
            summary_text = f"{main_text} ({num_val:g} {unit or 'hrs'})" + (f" [{category}]" if category else "")
        else:
            summary_text = main_text

        is_private = False
        if priv_col:
            pv = str(row.get(priv_col) or "").strip().lower()
            is_private = pv in ("true", "1", "yes", "y", "private", "confidential")

        tags = [category.lower()] if category else []
        atoms.append(
            {
                "id": new_id("ev"),
                "workspace_id": workspace_id,
                "source_name": safe_name,
                "source_type": source_type,
                "date": norm_date,
                "month": month,
                "text": summary_text[:800],
                "numeric_value": num_val,
                "unit": unit,
                "category": category or None,
                "tags": tags,
                "is_private": is_private,
            }
        )
    return atoms


def parse_ics_bytes(
    workspace_id: str, filename: str, raw: bytes, fallback_year: int = 2026
) -> list[dict[str, Any]]:
    cal = Calendar.from_ical(raw)
    safe_name = sanitize_filename(filename)
    atoms: list[dict[str, Any]] = []
    for idx, component in enumerate(cal.walk()):
        if component.name != "VEVENT" or idx >= MAX_ICS_EVENTS:
            continue
        summary = str(component.get("summary") or "Untitled event").strip()
        desc = str(component.get("description") or "").strip()
        dtstart = component.get("dtstart")
        dtend = component.get("dtend")

        start_dt = dtstart.dt if dtstart else None
        end_dt = dtend.dt if dtend else None
        hours = None
        if start_dt and end_dt:
            try:
                delta = (end_dt - start_dt).total_seconds()
                if 0 < delta <= 86400:
                    hours = round(delta / 3600.0, 2)
            except TypeError:
                pass

        if start_dt:
            norm_date, month = normalize_date(str(start_dt)[:10], fallback_year=fallback_year)
        else:
            norm_date, month = f"{fallback_year}-01-01", f"{fallback_year}-01"

        text = summary
        if hours is not None:
            text += f" ({hours:g} hrs)"
        if desc:
            text += f" — {desc[:220]}"

        atoms.append(
            {
                "id": new_id("ev"),
                "workspace_id": workspace_id,
                "source_name": safe_name,
                "source_type": "calendar",
                "date": norm_date,
                "month": month,
                "text": text[:800],
                "numeric_value": hours,
                "unit": "hrs" if hours is not None else None,
                "category": "meeting",
                "tags": ["calendar"],
                "is_private": False,
            }
        )
    return atoms


def parse_text_entries(
    workspace_id: str,
    source_name: str,
    source_type: str,
    text: str,
    default_date: Optional[str] = None,
    is_private: bool = False,
    fallback_year: int = 2026,
) -> list[dict[str, Any]]:
    """Split markdown/plain text into dated Evidence Atoms."""
    cleaned = text.strip()
    if not cleaned:
        return []

    safe_name = sanitize_filename(source_name)
    blocks = re.split(r"\n(?=#{1,3}\s)|\n\s*\n+", cleaned)
    atoms: list[dict[str, Any]] = []
    last_date, last_month = normalize_date(default_date, fallback_year=fallback_year)

    for block in blocks:
        b = block.strip()
        if len(b) < 8:
            continue
        found_date = None
        for pat in DATE_PATTERNS:
            m = pat.search(b[:80])
            if m:
                found_date = m.group(1)
                break
        if found_date:
            norm_date, month = normalize_date(found_date, fallback_year=fallback_year)
            last_date, last_month = norm_date, month
        else:
            norm_date, month = last_date, last_month

        block_private = is_private or ("[private]" in b.lower())
        display_text = re.sub(r"\[private\]", "", b, flags=re.IGNORECASE).strip()
        atoms.append(
            {
                "id": new_id("ev"),
                "workspace_id": workspace_id,
                "source_name": safe_name,
                "source_type": source_type,
                "date": norm_date,
                "month": month,
                "text": display_text[:900],
                "numeric_value": None,
                "unit": None,
                "category": source_type,
                "tags": [source_type],
                "is_private": block_private,
            }
        )
    return atoms


def parse_uploaded_file(
    workspace_id: str,
    filename: str,
    raw: bytes,
    fallback_year: int = 2026,
    explicit_mapping: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    lower = filename.lower()
    if lower.endswith(".csv"):
        return parse_csv_bytes(
            workspace_id,
            filename,
            raw,
            fallback_year=fallback_year,
            explicit_mapping=explicit_mapping,
        )
    if lower.endswith(".ics"):
        return parse_ics_bytes(workspace_id, filename, raw, fallback_year=fallback_year)
    text = raw.decode("utf-8", errors="replace")
    source_type = infer_source_type(filename)
    return parse_text_entries(
        workspace_id=workspace_id,
        source_name=filename,
        source_type=source_type,
        text=text,
        fallback_year=fallback_year,
    )
