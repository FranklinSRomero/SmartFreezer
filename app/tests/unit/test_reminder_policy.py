from datetime import datetime

from app.domain.rules.reminder_policy import build_reminder_schedule


def test_build_reminder_schedule_creates_warning_and_due_dates() -> None:
    expiry = datetime(2026, 4, 10, 9, 0, 0)
    schedule = build_reminder_schedule(expiry)

    assert len(schedule) == 2
    assert schedule[0].date().isoformat() == "2026-04-08"
    assert schedule[1].date().isoformat() == "2026-04-10"
