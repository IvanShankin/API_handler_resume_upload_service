from datetime import UTC, datetime
from typing import List, Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.repository_model import BaseRepository
from src.modules.events.models import (
    OutboxMessage,
    OutboxStatus,
    ProcessedMessage,
)


class OutboxRepository(BaseRepository[OutboxMessage]):
    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=OutboxMessage)

    def add_event(
        self,
        topic: str,
        payload: dict,
        key: Optional[str] = None,
    ) -> OutboxMessage:
        message = OutboxMessage(
            event_id=str(uuid4()),
            topic=topic,
            key=key,
            payload=payload,
            status=OutboxStatus.PENDING,
            attempts=0,
            available_at=datetime.now(UTC),
        )
        self.session.add(message)
        return message

    async def get_pending_batch(
        self,
        limit: int,
        now: datetime,
    ) -> List[OutboxMessage]:
        """
        Выбирает пачку ожидающих событий и блокирует их до конца транзакции.
        SKIP LOCKED позволяет запускать несколько воркеров без дублирования.
        """
        stmt = (
            select(OutboxMessage)
            .where(
                OutboxMessage.status == OutboxStatus.PENDING,
                OutboxMessage.available_at <= now,
            )
            .order_by(OutboxMessage.created_at.asc(), OutboxMessage.id.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_status(self, status: OutboxStatus) -> int:
        return await self.count(status=status)


class ProcessedMessagesRepository(BaseRepository[ProcessedMessage]):
    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=ProcessedMessage)

    async def exists(self, message_id: str) -> bool:
        stmt = select(ProcessedMessage.message_id).where(
            ProcessedMessage.message_id == message_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    def add_message(self, message_id: str, topic: str) -> ProcessedMessage:
        message = ProcessedMessage(message_id=message_id, topic=topic)
        self.session.add(message)
        return message
