from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import get_settings
from app.jobs.reminder_jobs import dispatch_due_reminders


class SchedulerRegistry:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.scheduler = AsyncIOScheduler(timezone=self.settings.default_timezone)
        self.started = False

    def start(self) -> None:
        if self.started:
            return
        self.scheduler.add_job(
            dispatch_due_reminders,
            "interval",
            seconds=self.settings.reminder_poll_seconds,
            id="dispatch_due_reminders",
            replace_existing=True,
        )
        self.scheduler.start()
        self.started = True

    def shutdown(self) -> None:
        if self.started:
            self.scheduler.shutdown(wait=False)
            self.started = False

    @property
    def status(self) -> str:
        return "running" if self.started else "stopped"


scheduler_registry = SchedulerRegistry()
