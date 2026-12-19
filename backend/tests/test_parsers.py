"""Unit tests for CSV, ICS, Markdown/TXT parsing and date normalization."""

from app.services.parsers import (
    extract_csv_preview,
    normalize_date,
    parse_csv_bytes,
    parse_ics_bytes,
    parse_text_entries,
    sanitize_filename,
)


def test_sanitize_filename_strips_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("weird<>file?.csv") == "weird_file_.csv"


def test_normalize_date_formats():
    assert normalize_date("2026-08-14") == ("2026-08-14", "2026-08")
    assert normalize_date("2026-03") == ("2026-03-01", "2026-03")
    assert normalize_date("Mar 12, 2026") == ("2026-03-12", "2026-03")


def test_parse_messy_csv_with_explicit_mapping():
    raw = (
        "WhenLogged,WhatHappened,CashOut,Bucket,KeepSecret\n"
        "2026-05-10,Late night ramen during sprint,48,takeout,no\n"
        "2026-05-15,Private therapy copay,150,health,yes\n"
    ).encode("utf-8")

    headers, sample, total = extract_csv_preview(raw)
    assert headers == ["WhenLogged", "WhatHappened", "CashOut", "Bucket", "KeepSecret"]
    assert total == 2
    assert len(sample) == 2

    atoms = parse_csv_bytes(
        "ws_test",
        "messy.csv",
        raw,
        explicit_mapping={
            "date_col": "WhenLogged",
            "text_col": "WhatHappened",
            "numeric_col": "CashOut",
            "category_col": "Bucket",
            "private_col": "KeepSecret",
            "source_type": "expense",
            "unit": "currency",
        },
    )
    assert len(atoms) == 2
    assert atoms[0]["month"] == "2026-05"
    assert atoms[0]["numeric_value"] == 48.0
    assert atoms[0]["is_private"] is False
    assert atoms[1]["is_private"] is True


def test_parse_ics_bytes():
    ics = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//YearLens Test//EN
BEGIN:VEVENT
SUMMARY:Architecture Review
DTSTART:20260410T090000Z
DTEND:20260410T110000Z
DESCRIPTION:Reviewed caching strategy
END:VEVENT
END:VCALENDAR
"""
    atoms = parse_ics_bytes("ws_test", "cal.ics", ics)
    assert len(atoms) == 1
    assert atoms[0]["source_type"] == "calendar"
    assert atoms[0]["date"] == "2026-04-10"
    assert atoms[0]["numeric_value"] == 2.0


def test_parse_text_detects_inline_private_tag():
    text = "2026-02-01 Great deep work week.\n\n2026-02-04 [private] Confidential doctor visit."
    atoms = parse_text_entries("ws_test", "notes.md", "journal", text)
    assert len(atoms) == 2
    assert atoms[0]["is_private"] is False
    assert atoms[1]["is_private"] is True
    assert "[private]" not in atoms[1]["text"].lower()
