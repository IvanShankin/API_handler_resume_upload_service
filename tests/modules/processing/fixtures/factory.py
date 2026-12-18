from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.processing.models import Processing
from tests.modules.processing.fixtures.models_dto import (
    CreateProcessingFixtureDTO,
)


async def create_processing_factory(
    session_db: AsyncSession,
    new_processing: Optional[CreateProcessingFixtureDTO] = None,
    user_id: Optional[int] = None,
    requirement_id: Optional[int] = None,
    resume_id: Optional[int] = None,
) -> Processing:
    if new_processing is None:
        if user_id is None or requirement_id is None or resume_id is None:
            raise ValueError(
                "user_id, requirement_id and resume_id are required for processing factory"
            )
        new_processing = CreateProcessingFixtureDTO(
            user_id=user_id,
            requirement_id=requirement_id,
            resume_id=resume_id,
        )

    processing = Processing(
        user_id=new_processing.user_id,
        requirement_id=new_processing.requirement_id,
        resume_id=new_processing.resume_id,
    )
    session_db.add(processing)
    await session_db.commit()
    await session_db.refresh(processing)
    return processing
