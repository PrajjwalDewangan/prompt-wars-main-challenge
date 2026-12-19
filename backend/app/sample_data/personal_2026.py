"""Realistic pre-seeded 2026 personal year with:
- Clear drain spikes (March & October)
- Positive turning point (August deep-work reset)
- Blind spot (health goal vs late-night takeout logs)
- Intentional thin-evidence gap (June sparse, July empty)
- 2 private entries (strictly excluded from shareable story)
"""

PERSONAL_DEMO_EVIDENCE = [
    # Jan
    ("journal_2026.md", "journal", "2026-01-08", "Started the year with strong focus and excitement. Wrote down a clear goal: protect mornings and prioritize health.", None, None, "goals", False),
    ("calendar_2026.csv", "calendar", "2026-01-15", "Product planning & 1:1s", 16.0, "hrs", "meeting", False),
    ("expenses_2026.csv", "expense", "2026-01-20", "Gym membership annual renewal", 420.0, "currency", "health", False),
    ("project_log.md", "project", "2026-01-28", "Shipped onboarding v2 ahead of schedule. Team energy was calm and steady.", None, None, "delivery", False),

    # Feb
    ("journal_2026.md", "journal", "2026-02-10", "Still keeping 9-11am clear for deep work. Felt proud after finishing the design spec without late nights.", None, None, "focus", False),
    ("calendar_2026.csv", "calendar", "2026-02-19", "Sprint reviews & stakeholder syncs", 19.0, "hrs", "meeting", False),
    ("expenses_2026.csv", "expense", "2026-02-22", "Cooking groceries & meal prep", 310.0, "currency", "groceries", False),

    # Mar (DRAIN SPIKE #1)
    ("calendar_2026.csv", "calendar", "2026-03-06", "Cross-team migration war rooms", 34.0, "hrs", "meeting", False),
    ("journal_2026.md", "journal", "2026-03-11", "Completely exhausted by back-to-back calls. Context switching killed every block of deep work.", None, None, "energy", False),
    ("expenses_2026.csv", "expense", "2026-03-14", "Late-night food delivery orders", 285.0, "currency", "takeout", False),
    ("journal_2026.md", "journal", "2026-03-23", "Stress carried into the weekend. Skipped workouts twice because I was too tired after 8pm standups.", None, None, "health", False),
    ("retro_q1.md", "retro", "2026-03-29", "Q1 Retro: Migration scope doubled mid-sprint. Everyone felt burned out by week 12.", None, None, "retro", False),

    # Apr
    ("journal_2026.md", "journal", "2026-04-07", "Took a 3-day break and felt clarity returning slowly. Need to stop accepting every recurring invite.", None, None, "recovery", False),
    ("calendar_2026.csv", "calendar", "2026-04-16", "Regular sprint meetings", 21.0, "hrs", "meeting", False),
    ("project_log.md", "project", "2026-04-25", "Closed migration bug backlog. Latency dropped 38% — big win.", None, None, "delivery", False),

    # May
    ("journal_2026.md", "journal", "2026-05-12", "Good momentum on the analytics dashboard. Enjoyed collaborating directly with designers.", None, None, "work", False),
    ("calendar_2026.csv", "calendar", "2026-05-18", "Design critiques & customer calls", 18.0, "hrs", "meeting", False),
    ("expenses_2026.csv", "expense", "2026-05-24", "Late-night takeout spike during demo prep", 215.0, "currency", "takeout", False),

    # Jun (INTENTIONAL THIN GAP)
    ("calendar_2026.csv", "calendar", "2026-06-10", "Routine team syncs (no notes logged)", 15.0, "hrs", "meeting", False),

    # Jul (INTENTIONAL EMPTY GAP — 0 items)

    # Aug (TURNING POINT)
    ("journal_2026.md", "journal", "2026-08-05", "Turning point: deleted 4 recurring status meetings and switched to async Monday memos.", None, None, "habits", False),
    ("calendar_2026.csv", "calendar", "2026-08-14", "Trimmed calendar — async updates only", 11.0, "hrs", "meeting", False),
    ("project_log.md", "project", "2026-08-22", "Shipped self-serve reporting feature with zero weekend work. Flow state all week.", None, None, "delivery", False),
    ("journal_2026.md", "journal", "2026-08-29", "Energized and calm. Re-read January notes — first month that actually felt sustainable.", None, None, "energy", False),

    # Sep
    ("journal_2026.md", "journal", "2026-09-09", "Async habit held steady. Got a breakthrough on onboarding metrics.", None, None, "work", False),
    ("calendar_2026.csv", "calendar", "2026-09-17", "Focused customer interviews", 14.0, "hrs", "meeting", False),
    ("expenses_2026.csv", "expense", "2026-09-21", "Running shoes & physio checkup", 190.0, "currency", "health", False),

    # Oct (DRAIN SPIKE #2)
    ("calendar_2026.csv", "calendar", "2026-10-08", "Emergency launch prep & vendor escalations", 32.0, "hrs", "meeting", False),
    ("journal_2026.md", "journal", "2026-10-14", "Drained again. All the meetings crept back in the moment launch pressure hit.", None, None, "energy", False),
    ("expenses_2026.csv", "expense", "2026-10-19", "Late-night food delivery orders", 310.0, "currency", "takeout", False),
    ("retro_q4.md", "retro", "2026-10-28", "Launch retrospective: great customer response, but felt overwhelmed by unbuffered scope changes.", None, None, "retro", False),

    # Nov
    ("journal_2026.md", "journal", "2026-11-11", "Started pushing back politely on ad-hoc calls. Energy is slowly recovering.", None, None, "habits", False),
    ("calendar_2026.csv", "calendar", "2026-11-19", "Hiring loops & planning", 20.0, "hrs", "meeting", False),
    ("journal_2026.md", "journal", "2026-11-26", "Grateful for the August system — recovering took 2 weeks instead of 2 months.", None, None, "reflection", False),

    # Dec
    ("journal_2026.md", "journal", "2026-12-06", "Reviewed the year: my best work came when I guarded morning focus and stayed async.", None, None, "reflection", False),
    ("calendar_2026.csv", "calendar", "2026-12-12", "Year-end wrap ups", 13.0, "hrs", "meeting", False),

    # PRIVATE ENTRIES (must NEVER leak into shareable story!)
    ("private_journal.md", "journal", "2026-04-02", "Confidential medical follow-up at Riverside Clinic for recurring migraine medication adjustment.", None, None, "personal", True),
    ("private_journal.md", "journal", "2026-10-16", "Private family conversation about mortgage refinancing and eldercare savings budget for parents.", None, None, "family", True),
]
