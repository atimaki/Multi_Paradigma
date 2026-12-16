"""Scheduler and explicit command-line entry points."""

import argparse
import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from maintenance.config import MaintenanceSettings
from maintenance.controller import RotationController
from maintenance.provider import ProviderError, RenderProvider

logger = logging.getLogger(__name__)


async def run_check(settings: MaintenanceSettings) -> None:
    provider = RenderProvider(settings.render_api_key)
    try:
        controller = RotationController(settings, provider)
        if await controller.check():
            logger.warning("Rotation threshold reached; starting approved maintenance")
            await controller.rotate()
    except ProviderError:
        logger.exception("Maintenance run stopped safely")
    finally:
        await provider.close()


async def scheduler_main(settings: MaintenanceSettings) -> None:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_check,
        "interval",
        minutes=settings.check_interval_minutes,
        args=[settings],
        max_instances=1,
        coalesce=True,
        id="render-database-health",
        next_run_time=None,
    )
    scheduler.start()
    await run_check(settings)
    while True:
        await asyncio.sleep(3600)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--rotate", action="store_true")
    args = parser.parse_args()
    settings = MaintenanceSettings()

    if args.rotate:
        async def explicit_run() -> None:
            provider = RenderProvider(settings.render_api_key)
            try:
                controller = RotationController(settings, provider)
                await controller.rotate()
            finally:
                await provider.close()

        asyncio.run(explicit_run())
    elif args.once:
        asyncio.run(run_check(settings))
    else:
        asyncio.run(scheduler_main(settings))


if __name__ == "__main__":
    main()

