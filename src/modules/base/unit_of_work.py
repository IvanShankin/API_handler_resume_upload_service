from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

if TYPE_CHECKING:
    from src.modules.events.repository import (
        OutboxRepository,
        ProcessedMessagesRepository,
    )
    from src.modules.processing.repository import ProcessingRepository
    from src.modules.requirements.repository import RequirementsRepository
    from src.modules.resumes.repository import ResumesRepository
    from src.modules.users.repository import UsersRepository


class IUnitOfWork(ABC):
    users: "UsersRepository"
    requirements: "RequirementsRepository"
    resumes: "ResumesRepository"
    processing: "ProcessingRepository"
    outbox: "OutboxRepository"
    processed_messages: "ProcessedMessagesRepository"
    session: Optional[AsyncSession]

    async def __aenter__(self) -> "IUnitOfWork":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            await self.rollback()
        else:
            await self.commit()

    @abstractmethod
    async def commit(self) -> None:
        """Зафиксировать текущую транзакцию."""
        raise NotImplementedError

    @abstractmethod
    async def rollback(self) -> None:
        """Откатить текущую транзакцию."""
        raise NotImplementedError

    @abstractmethod
    async def refresh(self, instance: object) -> None:
        """Обновить состояние объекта из БД."""
        raise NotImplementedError

    @abstractmethod
    async def flush(self) -> None:
        """Сбросить изменения в буфер БД без коммита."""
        raise NotImplementedError


class SqlAlchemyUnitOfWork(IUnitOfWork):
    """
    Реализация Unit of Work для SQLAlchemy 2.0 AsyncSession.
    Управляет атомарными транзакциями и предоставляет единую точку доступа
    к репозиториям доменных модулей.
    """

    def __init__(
        self,
        session_factory: Optional[async_sessionmaker[AsyncSession]] = None,
        session: Optional[AsyncSession] = None,
    ):
        self.session_factory = session_factory
        self.session = session
        self._is_external_session = session is not None

        if self.session is not None:
            self._init_repositories(self.session)

    def _init_repositories(self, session: AsyncSession) -> None:
        from src.modules.events.repository import (
            OutboxRepository,
            ProcessedMessagesRepository,
        )
        from src.modules.processing.repository import ProcessingRepository
        from src.modules.requirements.repository import RequirementsRepository
        from src.modules.resumes.repository import ResumesRepository
        from src.modules.users.repository import UsersRepository

        self.users = UsersRepository(session=session)
        self.requirements = RequirementsRepository(session=session)
        self.resumes = ResumesRepository(session=session)
        self.processing = ProcessingRepository(session=session)
        self.outbox = OutboxRepository(session=session)
        self.processed_messages = ProcessedMessagesRepository(session=session)

    async def __aenter__(self) -> "SqlAlchemyUnitOfWork":
        if self.session is None:
            if self.session_factory is None:
                raise RuntimeError("Unit of Work has no session and no session factory")
            self.session = self.session_factory()
            self._is_external_session = False

        self._init_repositories(self.session)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if exc_type is not None:
                await self.rollback()
            else:
                await self.commit()
        finally:
            if not self._is_external_session and self.session is not None:
                await self.session.close()

    async def commit(self) -> None:
        if self.session is not None:
            await self.session.commit()

    async def rollback(self) -> None:
        if self.session is not None:
            await self.session.rollback()

    async def refresh(self, instance: object) -> None:
        if self.session is not None:
            await self.session.refresh(instance)

    async def flush(self) -> None:
        if self.session is not None:
            await self.session.flush()
