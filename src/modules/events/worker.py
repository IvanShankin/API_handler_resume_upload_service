import asyncio
import logging
from typing import Optional

from src.modules.events.service import OutboxDispatcherService

logger = logging.getLogger(__name__)


class OutboxWorker:
    """Фоновый воркер, периодически отправляющий события из outbox в Kafka."""

    def __init__(
        self,
        dispatcher: OutboxDispatcherService,
        poll_interval_seconds: float,
    ):
        self.dispatcher = dispatcher
        self.poll_interval_seconds = poll_interval_seconds
        self._stop_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run(), name="outbox-worker")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is None:
            return
        try:
            await asyncio.wait_for(self._task, timeout=10)
        except asyncio.TimeoutError:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        finally:
            self._task = None

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                await self.dispatcher.dispatch_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception(f"Outbox dispatcher iteration failed: {exc}")

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.poll_interval_seconds,
                )
            except asyncio.TimeoutError:
                pass
