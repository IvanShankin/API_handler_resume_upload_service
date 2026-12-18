from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.requirements.models import Requirement
from tests.helpers.functions import random_string
from tests.modules.requirements.fixtures.models_dto import (
    CreateRequirementFixtureDTO,
)


async def create_requirement_factory(
    session_db: AsyncSession,
    new_requirement: Optional[CreateRequirementFixtureDTO] = None,
    user_id: Optional[int] = None,
) -> Requirement:
    if new_requirement is None:
        if user_id is None:
            raise ValueError("user_id is required for requirement factory")
        new_requirement = CreateRequirementFixtureDTO(user_id=user_id)

    requirement = Requirement(
        user_id=new_requirement.user_id,
        requirement=new_requirement.requirement or f"Requirement {random_string()}",
    )
    session_db.add(requirement)
    await session_db.commit()
    await session_db.refresh(requirement)
    return requirement
