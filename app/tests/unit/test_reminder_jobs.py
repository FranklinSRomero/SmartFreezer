from sqlalchemy.exc import ProgrammingError

from app.jobs import reminder_jobs


class FakeSession:
    async def rollback(self) -> None:
        return None

    async def commit(self) -> None:
        return None


class FakeSessionContext:
    async def __aenter__(self) -> FakeSession:
        return FakeSession()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None


class FailingReminderRepository:
    def __init__(self, _session) -> None:
        pass

    async def due(self, _now):
        raise ProgrammingError("select", {}, Exception("missing relation"))


def test_dispatch_due_reminders_ignores_missing_tables(monkeypatch) -> None:
    monkeypatch.setattr(reminder_jobs, "SessionLocal", lambda: FakeSessionContext())
    monkeypatch.setattr(reminder_jobs, "ReminderRepository", FailingReminderRepository)

    async def run() -> None:
        await reminder_jobs.dispatch_due_reminders()

    import asyncio

    asyncio.run(run())
