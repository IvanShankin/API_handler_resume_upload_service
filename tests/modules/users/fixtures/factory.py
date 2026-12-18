from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.users.models import User
from tests.helpers.functions import random_string
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO


async def create_user_factory(
    session_db: AsyncSession,
    new_user: Optional[CreateUserFixtureDTO] = None,
) -> User:
    if new_user is None:
        new_user = CreateUserFixtureDTO()

    if new_user.user_id is None:
        max_id = await session_db.scalar(select(func.max(User.user_id)))
        user_id = (max_id or 0) + 1
    else:
        user_id = new_user.user_id

    user = User(
        user_id=user_id,
        username=new_user.username or random_string(),
        full_name=new_user.full_name or random_string(),
    )
    session_db.add(user)
    await session_db.commit()
    await session_db.refresh(user)
    return user
