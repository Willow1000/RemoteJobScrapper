import logging
import time
from typing import Callable

logger = logging.getLogger(__name__)


def run_daily_scheduler(task: Callable[[], None], daily_time: str = "08:00") -> None:
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError as exc:
        raise RuntimeError(
            "APScheduler is required for --schedule daily. "
            "Install with: pip install apscheduler"
        ) from exc

    if ":" not in daily_time:
        raise ValueError("daily_time must be HH:MM, e.g. 08:00")

    hour_str, minute_str = daily_time.split(":", 1)
    hour = int(hour_str)
    minute = int(minute_str)

    logger.info("Scheduler enabled: daily at %02d:%02d", hour, minute)
    logger.info("Running initial pipeline execution now...")
    task()

    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(task, CronTrigger(hour=hour, minute=minute), id="daily_job_run")

    logger.info("Scheduler started. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped by user.")
        time.sleep(0.1)
