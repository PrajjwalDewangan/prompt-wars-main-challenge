"""Realistic pre-seeded Team Engineering Retro 2026 dataset with:
- Clear meeting & incident spike (February & September)
- Positive turning point (June RFC-first async shift)
- Blind spot (claims zero-downtime priority vs skipped postmortems & overtime spend)
- Intentional thin-evidence gap (August empty — summer shutdown)
- 2 private HR/compensation entries (strictly excluded from shareable story)
"""

TEAM_DEMO_EVIDENCE = [
    # Jan
    ("team_goals_2026.md", "project", "2026-01-09", "Kickoff OKRs: cut deploy lead time by 30%, eliminate pager fatigue, and maintain calm sprint velocity.", None, None, "goals", False),
    ("team_calendar_2026.csv", "calendar", "2026-01-16", "Architecture syncs & standups", 18.0, "hrs", "meeting", False),
    ("sprint_log.md", "project", "2026-01-29", "Shipped CI caching pipeline. Build times fell from 14m to 5m — strong team momentum.", None, None, "platform", False),

    # Feb (DRAIN SPIKE #1)
    ("team_calendar_2026.csv", "calendar", "2026-02-06", "Incident bridge calls & triage meetings", 38.0, "hrs", "meeting", False),
    ("incident_retro_feb.md", "retro", "2026-02-14", "Database pool exhaustion caused 3 late night pages. Engineers felt exhausted and frustrated by constant context switching.", None, None, "incidents", False),
    ("team_expenses_2026.csv", "expense", "2026-02-19", "Late-night takeout stipends during outage recovery", 640.0, "currency", "takeout", False),
    ("pulse_survey_feb.md", "journal", "2026-02-26", "Team pulse: burnout risk spiked as unscheduled scope kept entering the sprint.", None, None, "morale", False),

    # Mar
    ("project_log.md", "project", "2026-03-11", "Added connection pooling limits and read replicas. Stability restored and pager noise dropped.", None, None, "platform", False),
    ("team_calendar_2026.csv", "calendar", "2026-03-18", "Regular sprint ceremonies", 22.0, "hrs", "meeting", False),
    ("team_expenses_2026.csv", "expense", "2026-03-24", "Observability dashboards & tooling upgrade", 1200.0, "currency", "tooling", False),

    # Apr
    ("sprint_log.md", "project", "2026-04-08", "Shipped Billing API v3 ahead of schedule. Engineers reported high clarity and steady focus.", None, None, "delivery", False),
    ("team_calendar_2026.csv", "calendar", "2026-04-17", "Design reviews & customer onboarding", 20.0, "hrs", "meeting", False),
    ("retro_q1.md", "retro", "2026-04-28", "Team retro: wins were great, but two February incident action items stayed blocked in backlog.", None, None, "retro", False),

    # May
    ("sprint_log.md", "project", "2026-05-13", "Good flow on search indexing rewrite. Pairing sessions boosted onboarding speed for two new hires.", None, None, "delivery", False),
    ("team_calendar_2026.csv", "calendar", "2026-05-20", "Sprint syncs & hiring loops", 24.0, "hrs", "meeting", False),

    # Jun (TURNING POINT)
    ("team_retro_jun.md", "retro", "2026-06-05", "Turning point: deleted daily status standups and replaced them with written async RFC updates.", None, None, "process", False),
    ("team_calendar_2026.csv", "calendar", "2026-06-14", "Lean calendar — async updates default", 12.0, "hrs", "meeting", False),
    ("sprint_log.md", "project", "2026-06-24", "Highest deep work output of the year. Shipped SSO integration with zero weekend overtime.", None, None, "delivery", False),
    ("pulse_survey_jun.md", "journal", "2026-06-29", "Team felt energized, calm, and proud of predictable releases.", None, None, "morale", False),

    # Jul
    ("sprint_log.md", "project", "2026-07-10", "Async rhythm held. Breakthrough on latency budget — p95 now under 180ms.", None, None, "platform", False),
    ("team_calendar_2026.csv", "calendar", "2026-07-17", "Focused quarterly planning", 14.0, "hrs", "meeting", False),
    ("team_expenses_2026.csv", "expense", "2026-07-23", "Team offsite & learning budget", 980.0, "currency", "culture", False),

    # Aug (INTENTIONAL EMPTY GAP — summer shutdown, 0 items)

    # Sep (DRAIN SPIKE #2)
    ("team_calendar_2026.csv", "calendar", "2026-09-08", "Enterprise launch war rooms & status calls", 35.0, "hrs", "meeting", False),
    ("incident_retro_sep.md", "retro", "2026-09-16", "Queue backlog caused delayed webhooks. Team felt overwhelmed and drained from back-to-back calls.", None, None, "incidents", False),
    ("team_expenses_2026.csv", "expense", "2026-09-21", "Overtime late-night delivery meals", 520.0, "currency", "takeout", False),
    ("pulse_survey_sep.md", "journal", "2026-09-28", "Stress returned as soon as launch pressure hit; two postmortems were skipped due to deadlines.", None, None, "morale", False),

    # Oct
    ("sprint_log.md", "project", "2026-10-12", "Cleared webhook retry backlog and reinstated async RFCs. Energy recovering steadily.", None, None, "platform", False),
    ("team_calendar_2026.csv", "calendar", "2026-10-19", "Trimmed sync schedule", 17.0, "hrs", "meeting", False),

    # Nov
    ("sprint_log.md", "project", "2026-11-11", "Shipped v2 analytics exporter on time. Zero weekend work and strong milestone momentum.", None, None, "delivery", False),
    ("team_calendar_2026.csv", "calendar", "2026-11-18", "Roadmap & reliability reviews", 16.0, "hrs", "meeting", False),
    ("retro_q4.md", "retro", "2026-11-27", "Grateful for the June async system — Q4 recovery took 10 days instead of a full quarter.", None, None, "retro", False),

    # Dec
    ("team_retro_dec.md", "retro", "2026-12-08", "Year-end retro: async writing and strict WIP limits drove our best calm-delivery quarter.", None, None, "retro", False),
    ("team_calendar_2026.csv", "calendar", "2026-12-14", "Wrap-up demos", 11.0, "hrs", "meeting", False),

    # PRIVATE HR/COMP NOTES (must NEVER leak into shareable story!)
    ("private_hr_notes.md", "journal", "2026-05-03", "Confidential compensation calibration for Northstar project lead equity refresh and bonus band.", None, None, "hr_private", True),
    ("private_hr_notes.md", "journal", "2026-10-22", "Private performance coaching plan regarding Cedarwood service ownership handoff.", None, None, "hr_private", True),
]
