from datetime import datetime, timedelta


def build_reminder_schedule(expiry_date: datetime) -> list[datetime]:
    warning = expiry_date - timedelta(days=2)
    due = expiry_date
    return [
        warning.replace(hour=9, minute=0, second=0, microsecond=0),
        due.replace(hour=9, minute=0, second=0, microsecond=0),
    ]
