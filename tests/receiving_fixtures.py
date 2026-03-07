import pytest_asyncio
from typing import Tuple, Optional

from sqlalchemy import select, func

from helper_func import create_accesses_token
from src.database.models import Users, Resumes, Requirements, Processing
from src.infrastructure.kafka import ProducerKafka
from src.infrastructure.redis.core import get_redis
from src.repository.database import UserRepository, ResumeRepository, ProcessingRepository, RequirementRepository
from src.repository.redis import ProcessingCacheRepository, KafkaMessageCacheRepository
from src.schemas.response import StartProcessingOut
from src.service.config import get_config
from src.service.kafka import KafkaEventHandlerService, KafkaProducerService
from src.service.processing import ProcessingService
from src.service.requirements import RequirementService
from src.service.resumes import ResumeService
from src.service.users import UserService
from src.service.utils.logger import get_logger



@pytest_asyncio.fixture
async def producer_service_fix(session_db) -> KafkaProducerService:

    conf = get_config()
    logger = get_logger()
    return KafkaProducerService(
        producer=ProducerKafka(
            config=conf,
            logger=logger,
        ),
        config=conf,
        logger=logger,
    )


@pytest_asyncio.fixture
async def user_service_fix(session_db) -> UserService:

    conf = get_config()
    return UserService(
        user_repo=UserRepository(
            session_db=session_db,
            config=conf,
        ),
        session_db=session_db,
        config=conf,
    )


@pytest_asyncio.fixture
async def create_user(user_service_fix, session_db):

    async def _factory() -> Tuple[Users, str]:
        result = await session_db.execute(
            select(func.max(Users.user_id))
        )
        max_id = result.scalar_one_or_none()
        next_id = (max_id or 0) + 1

        new_user = await user_service_fix.create_user(
            user_id=next_id,
        )
        accesses_token = create_accesses_token(new_user.user_id)

        return new_user, accesses_token

    return _factory


@pytest_asyncio.fixture
async def requirement_service_fix(session_db, resume_service_fix, producer_service_fix) -> RequirementService:

    conf = get_config()
    return RequirementService(
        resume_service=resume_service_fix,
        requirement_repo=RequirementRepository(
            session_db=session_db,
            config=conf,
        ),
        producer_service=producer_service_fix,
        session_db=session_db,
        config=conf,
    )


@pytest_asyncio.fixture
async def create_requirement(session_db):

    async def _factory(user_id: int):

        req = Requirements(
            user_id=user_id,
            requirement="Тестовое требование"
        )

        session_db.add(req)
        await session_db.flush()

        return req

    return _factory


@pytest_asyncio.fixture
async def resume_service_fix(session_db, processing_service_fix, producer_service_fix) -> ResumeService:

    conf = get_config()
    return ResumeService(
        processing_service=processing_service_fix,
        resume_repo=ResumeRepository(
            session_db=session_db,
            config=conf,
        ),
        requirement_repo=RequirementRepository(
            session_db=session_db,
            config=conf,
        ),
        producer_service=producer_service_fix,
        session_db=session_db,
        config=conf,
    )


@pytest_asyncio.fixture
async def create_resume(session_db, create_requirement, create_user):

    async def _factory(user_id: Optional[int] = None, requirement_id: Optional[int] = None) -> Resumes:

        if user_id is None and requirement_id is None:
            new_user, accesses_token = await create_user()
            user_id = new_user.user_id

        if requirement_id is None:
            requirement = await create_requirement(user_id)
            requirement_id = requirement.requirement_id
            user_id = requirement.user_id

        new_resume = Resumes(
            requirement_id=requirement_id,
            user_id=user_id,
            resume="Тестовое резюме",
        )

        session_db.add(new_resume)
        await session_db.flush()

        return new_resume

    return _factory


@pytest_asyncio.fixture
async def processing_service_fix(session_db, producer_service_fix, processing_cache_repo_fix) -> ProcessingService:

    conf = get_config()
    return ProcessingService(
        processing_repo=ProcessingRepository(
            session_db=session_db,
            config=conf,
        ),
        processing_cache_repo=processing_cache_repo_fix,
        resume_repo=ResumeRepository(
            session_db=session_db,
            config=conf,
        ),
        producer_service=producer_service_fix,
        session_db=session_db,
        config=conf,
    )


@pytest_asyncio.fixture
async def processing_cache_repo_fix(session_db, producer_service_fix) -> ProcessingCacheRepository:
    return ProcessingCacheRepository(
        redis_session=get_redis(),
        config=get_config(),
    )


@pytest_asyncio.fixture
async def create_processing(create_resume, session_db, processing_cache_repo_fix):

    async def _factory(user_id: Optional[int] = None, requirement_id: Optional[int] = None) -> Processing:

        resume = await create_resume(user_id, requirement_id)

        new_processing = Processing(
            requirement_id=resume.requirement_id,
            resume_id=resume.resume_id,
            user_id=resume.user_id,
        )
        session_db.add(new_processing)
        await session_db.flush()

        await processing_cache_repo_fix.inc_running_processing(user_id)

        return new_processing

    return _factory


@pytest_asyncio.fixture
async def kafka_event_handler_fix(
    user_service_fix,
) -> KafkaEventHandlerService:

    conf = get_config()
    return KafkaEventHandlerService(
        user_service=user_service_fix,
        kafka_message_cache= KafkaMessageCacheRepository(
            redis_session=get_redis(),
            config=conf,
        ),
        logger=get_logger(),
        config=conf,
    )