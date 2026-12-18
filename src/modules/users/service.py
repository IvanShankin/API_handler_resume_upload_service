import logging
from typing import Optional

from sqlalchemy.exc import IntegrityError

from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.events.models_dto import UserCreatedEvent
from src.modules.users.models import User
from src.modules.users.models_dto import CreateUserDTO, UserDTO

logger = logging.getLogger(__name__)


class UsersService:
    def __init__(self, uow: IUnitOfWork):
        self.uow = uow

    async def get_user_by_id(self, user_id: int) -> Optional[UserDTO]:
        user = await self.uow.users.get_by_id(user_id)
        return UserDTO.model_validate(user) if user else None

    async def get_user_orm(self, user_id: int) -> Optional[User]:
        return await self.uow.users.get_by_id(user_id)

    async def handle_user_created(
        self,
        event: UserCreatedEvent,
        message_id: str,
        topic: str,
    ) -> bool:
        """
        Обрабатывает событие user.created идемпотентно.
        Возвращает True, если сообщение было обработано впервые.
        """
        if await self.uow.processed_messages.exists(message_id):
            logger.info(f"Kafka message {message_id} was already processed, skipping.")
            return False

        user = await self.uow.users.get_by_id(event.user_id)
        if user is None:
            user = await self.uow.users.add_user(
                CreateUserDTO(
                    user_id=event.user_id,
                    username=event.username,
                    full_name=event.full_name or None,
                    created_at=event.created_at,
                )
            )
        else:
            # Проекция профиля: авторитетным источником остаётся auth service.
            user.username = event.username
            user.full_name = event.full_name or None

        self.uow.processed_messages.add_message(
            message_id=message_id,
            topic=topic,
        )

        try:
            await self.uow.commit()
        except IntegrityError:
            # Сообщение могло быть обработано параллельным консьюмером.
            await self.uow.rollback()
            if await self.uow.processed_messages.exists(message_id):
                logger.info(
                    f"Kafka message {message_id} was processed concurrently, skipping."
                )
                return False
            raise

        return True
