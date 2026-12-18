import asyncio

from fastapi import status
from sqlalchemy import func, select

from src.modules.base.orm_dto import PaginatedResponse
from src.modules.events.models import OutboxMessage
from src.modules.events.models_dto import (
    ProcessingDeletedEvent,
    ProcessingRequestedEvent,
)
from src.modules.processing.models import Processing
from src.modules.processing.models_dto import (
    DeleteProcessingResponseDTO,
    ProcessingResponseDTO,
    StartProcessingResponseDTO,
)
from src.modules.resumes.models import Resume
from tests.helpers.functions import auth_headers


async def test_start_processing_and_publish_outbox(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    config_fix,
    test_session_factory,
    dispatch_outbox,
    fake_kafka_producer,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    resume = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )

    response = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": resume.resume_id},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_202_ACCEPTED
    response_dto = StartProcessingResponseDTO.model_validate(response.json())
    assert response_dto.status == "Processing started"

    async with test_session_factory() as session:
        processing_db = await session.get(
            Processing, response_dto.processing_id
        )
        assert processing_db is not None
        assert processing_db.user_id == user.user_id
        assert processing_db.resume_id == resume.resume_id
        assert processing_db.requirement_id == requirement.requirement_id

        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.processing_requested
                )
            )
        ).scalar_one()
        event = ProcessingRequestedEvent.model_validate(outbox_message.payload)
        assert event.processing_id == response_dto.processing_id
        assert event.resume == resume.resume
        assert event.requirement == requirement.requirement

    await dispatch_outbox()
    assert len(fake_kafka_producer.all_message) == 1
    assert (
        fake_kafka_producer.all_message[0].topic
        == config_fix.kafka.processing_requested
    )


async def test_start_processing_requires_owned_resume(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    config_fix,
):
    owner = await create_user_fixture()
    stranger = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=owner.user_id)
    resume = await create_resume_fixture(
        user_id=owner.user_id,
        requirement_id=requirement.requirement_id,
    )

    response = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": resume.resume_id},
        headers=auth_headers(stranger.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


async def test_start_processing_missing_resume_returns_404(
    client_for_tests,
    create_user_fixture,
    config_fix,
):
    user = await create_user_fixture()

    response = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": 999999},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND


async def test_processing_quota_and_redis_block(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    config_fix,
    test_session_factory,
    fake_redis_client,
    monkeypatch,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    resume = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )
    monkeypatch.setattr(config_fix.uploads, "max_active_processing", 1)
    headers = auth_headers(user.user_id, config_fix)

    first_response = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": resume.resume_id},
        headers=headers,
    )
    assert first_response.status_code == status.HTTP_202_ACCEPTED

    second_response = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": resume.resume_id},
        headers=headers,
    )
    assert second_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    block_key = f"upload:processing:block:{user.user_id}"
    assert await fake_redis_client.exists(block_key) == 1

    blocked_response = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": resume.resume_id},
        headers=headers,
    )
    assert blocked_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

    async with test_session_factory() as session:
        processing_count = await session.scalar(
            select(func.count()).select_from(Processing)
        )
        outbox_count = await session.scalar(
            select(func.count()).select_from(OutboxMessage)
        )
        assert processing_count == 1
        assert outbox_count == 1

    # После снятия блокировки и удаления обработки пользователь снова может стартовать.
    await fake_redis_client.delete(block_key)
    processing_id = StartProcessingResponseDTO.model_validate(
        first_response.json()
    ).processing_id
    delete_response = await client_for_tests.request(
        "DELETE",
        "/processing",
        json={"processing_ids": [processing_id]},
        headers=headers,
    )
    assert delete_response.status_code == status.HTTP_200_OK

    start_again = await client_for_tests.post(
        "/processing/start",
        json={"resume_id": resume.resume_id},
        headers=headers,
    )
    assert start_again.status_code == status.HTTP_202_ACCEPTED


async def test_processing_quota_is_concurrency_safe(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    config_fix,
    test_session_factory,
    monkeypatch,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    resume = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )
    monkeypatch.setattr(config_fix.uploads, "max_active_processing", 1)
    headers = auth_headers(user.user_id, config_fix)

    async def start():
        return await client_for_tests.post(
            "/processing/start",
            json={"resume_id": resume.resume_id},
            headers=headers,
        )

    responses = await asyncio.gather(start(), start())
    response_statuses = sorted(response.status_code for response in responses)
    assert response_statuses == [
        status.HTTP_202_ACCEPTED,
        status.HTTP_429_TOO_MANY_REQUESTS,
    ]

    async with test_session_factory() as session:
        processing_count = await session.scalar(
            select(func.count()).select_from(Processing)
        )
        assert processing_count == 1


async def test_list_processing_pagination_and_filter(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    create_processing_fixture,
    config_fix,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    resume_one = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )
    resume_two = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )
    await create_processing_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
        resume_id=resume_one.resume_id,
    )
    await create_processing_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
        resume_id=resume_two.resume_id,
    )

    response = await client_for_tests.get(
        "/processing",
        params={"resume_id": resume_one.resume_id},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    page = PaginatedResponse[ProcessingResponseDTO].model_validate(
        response.json()
    )
    assert page.total == 1
    assert page.items[0].resume_id == resume_one.resume_id

    all_response = await client_for_tests.get(
        "/processing",
        headers=auth_headers(user.user_id, config_fix),
    )
    all_page = PaginatedResponse[ProcessingResponseDTO].model_validate(
        all_response.json()
    )
    assert all_page.total == 2


async def test_get_processing_detail(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    create_processing_fixture,
    config_fix,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    resume = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )
    processing = await create_processing_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
        resume_id=resume.resume_id,
    )

    response = await client_for_tests.get(
        f"/processing/{processing.processing_id}",
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    response_dto = ProcessingResponseDTO.model_validate(response.json())
    assert response_dto.processing_id == processing.processing_id


async def test_processing_access_is_owner_only(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    create_processing_fixture,
    config_fix,
):
    owner = await create_user_fixture()
    stranger = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=owner.user_id)
    resume = await create_resume_fixture(
        user_id=owner.user_id,
        requirement_id=requirement.requirement_id,
    )
    processing = await create_processing_fixture(
        user_id=owner.user_id,
        requirement_id=requirement.requirement_id,
        resume_id=resume.resume_id,
    )

    headers = auth_headers(stranger.user_id, config_fix)
    detail_response = await client_for_tests.get(
        f"/processing/{processing.processing_id}",
        headers=headers,
    )
    assert detail_response.status_code == status.HTTP_403_FORBIDDEN

    delete_response = await client_for_tests.request(
        "DELETE",
        "/processing",
        json={"processing_ids": [processing.processing_id]},
        headers=headers,
    )
    assert delete_response.status_code == status.HTTP_403_FORBIDDEN


async def test_delete_processing_publishes_event(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    create_processing_fixture,
    config_fix,
    test_session_factory,
    dispatch_outbox,
    fake_kafka_producer,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    resume = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
    )
    processing = await create_processing_fixture(
        user_id=user.user_id,
        requirement_id=requirement.requirement_id,
        resume_id=resume.resume_id,
    )

    response = await client_for_tests.request(
        "DELETE",
        "/processing",
        json={"processing_ids": [processing.processing_id]},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    response_dto = DeleteProcessingResponseDTO.model_validate(response.json())
    assert response_dto.processing_ids == [processing.processing_id]

    async with test_session_factory() as session:
        assert await session.get(Processing, processing.processing_id) is None
        assert await session.get(Resume, resume.resume_id) is not None

        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.processing_deleted
                )
            )
        ).scalar_one()
        event = ProcessingDeletedEvent.model_validate(outbox_message.payload)
        assert event.processing_ids == [processing.processing_id]
        assert event.resume_ids == [resume.resume_id]

    await dispatch_outbox()
    assert len(fake_kafka_producer.all_message) == 1
    assert (
        fake_kafka_producer.all_message[0].topic
        == config_fix.kafka.processing_deleted
    )
