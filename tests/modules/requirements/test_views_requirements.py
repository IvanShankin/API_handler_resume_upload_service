import pytest
from fastapi import status
from sqlalchemy import func, select

from src.modules.base.orm_dto import PaginatedResponse
from src.modules.events.models import OutboxMessage, OutboxStatus
from src.modules.events.models_dto import (
    RequirementCreatedEvent,
    RequirementDeletedEvent,
)
from src.modules.requirements.models import Requirement
from src.modules.requirements.models_dto import (
    DeleteRequirementsResponseDTO,
    RequirementResponseDTO,
)
from tests.helpers.functions import (
    auth_headers,
    make_docx_bytes,
    make_pdf_bytes,
    make_txt_bytes,
)
from tests.modules.requirements.fixtures.models_dto import (
    CreateRequirementFixtureDTO,
)


async def test_create_requirement_text_and_publish_outbox(
    client_for_tests,
    create_user_fixture,
    config_fix,
    test_session_factory,
    dispatch_outbox,
    fake_kafka_producer,
):
    user = await create_user_fixture()
    content = "Требования к резюме: Python, FastAPI, PostgreSQL"

    response = await client_for_tests.post(
        "/requirements/text",
        json={"requirement": content},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_201_CREATED
    response_dto = RequirementResponseDTO.model_validate(response.json())
    assert response_dto.user_id == user.user_id
    assert response_dto.requirement == content

    async with test_session_factory() as session:
        requirement_db = await session.get(
            Requirement, response_dto.requirement_id
        )
        assert requirement_db is not None
        assert requirement_db.requirement == content

        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.requirement_created
                )
            )
        ).scalar_one()
        assert outbox_message.status == OutboxStatus.PENDING
        assert outbox_message.key == str(user.user_id)
        event = RequirementCreatedEvent.model_validate(outbox_message.payload)
        assert event.requirement_id == response_dto.requirement_id
        assert event.requirement == content
        event_id = outbox_message.event_id

    published = await dispatch_outbox()
    assert published == 1
    assert len(fake_kafka_producer.all_message) == 1

    message = fake_kafka_producer.all_message[0]
    assert message.topic == config_fix.kafka.requirement_created
    assert message.value["requirement_id"] == response_dto.requirement_id
    assert message.value["requirement"] == content
    assert message.key == str(user.user_id)
    assert message.headers["event-id"] == event_id

    async with test_session_factory() as session:
        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(OutboxMessage.event_id == event_id)
            )
        ).scalar_one()
        assert outbox_message.status == OutboxStatus.PUBLISHED
        assert outbox_message.published_at is not None
        assert outbox_message.attempts == 1


@pytest.mark.parametrize(
    "filename, builder",
    [
        ("requirement.txt", make_txt_bytes),
        ("requirement.docx", make_docx_bytes),
        ("requirement.pdf", make_pdf_bytes),
    ],
)
async def test_create_requirement_from_supported_file(
    client_for_tests,
    create_user_fixture,
    config_fix,
    filename,
    builder,
):
    user = await create_user_fixture()
    content = "file requirement content"

    response = await client_for_tests.post(
        "/requirements/file",
        files={"file": (filename, builder(content), "application/octet-stream")},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_201_CREATED
    response_dto = RequirementResponseDTO.model_validate(response.json())
    assert content in response_dto.requirement


@pytest.mark.parametrize(
    "filename, file_content, expected_status",
    [
        ("requirement.doc", b"legacy word document", status.HTTP_415_UNSUPPORTED_MEDIA_TYPE),
        ("requirement.pdf", b"not a pdf", status.HTTP_400_BAD_REQUEST),
        ("requirement.txt", b"", status.HTTP_400_BAD_REQUEST),
        ("requirement.txt", b"   ", status.HTTP_400_BAD_REQUEST),
    ],
)
async def test_create_requirement_file_validation_errors(
    client_for_tests,
    create_user_fixture,
    config_fix,
    filename,
    file_content,
    expected_status,
):
    user = await create_user_fixture()

    response = await client_for_tests.post(
        "/requirements/file",
        files={"file": (filename, file_content, "application/octet-stream")},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == expected_status


async def test_create_requirement_too_many_characters(
    client_for_tests,
    create_user_fixture,
    config_fix,
    test_session_factory,
    monkeypatch,
):
    user = await create_user_fixture()
    monkeypatch.setattr(config_fix.uploads, "max_requirement_chars", 5)

    response = await client_for_tests.post(
        "/requirements/text",
        json={"requirement": "too long content"},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_413_CONTENT_TOO_LARGE
    async with test_session_factory() as session:
        outbox_count = await session.scalar(
            select(func.count()).select_from(OutboxMessage)
        )
        assert outbox_count == 0


async def test_create_requirement_file_too_large(
    client_for_tests,
    create_user_fixture,
    config_fix,
    monkeypatch,
):
    user = await create_user_fixture()
    monkeypatch.setattr(config_fix.uploads, "max_file_size_bytes", 5)

    response = await client_for_tests.post(
        "/requirements/file",
        files={"file": ("requirement.txt", b"1234567890", "text/plain")},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_413_CONTENT_TOO_LARGE


async def test_create_requirement_empty_text_returns_422(
    client_for_tests,
    create_user_fixture,
    config_fix,
):
    user = await create_user_fixture()

    response = await client_for_tests.post(
        "/requirements/text",
        json={"requirement": ""},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid.token.value"},
    ],
)
async def test_requirements_require_auth(client_for_tests, headers):
    response = await client_for_tests.get("/requirements", headers=headers)
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


async def test_requirement_access_is_owner_only(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
    test_session_factory,
):
    owner = await create_user_fixture()
    stranger = await create_user_fixture()
    requirement = await create_requirement_fixture(
        CreateRequirementFixtureDTO(
            user_id=owner.user_id,
            requirement="owner requirement",
        )
    )

    headers = auth_headers(stranger.user_id, config_fix)
    get_response = await client_for_tests.get(
        f"/requirements/{requirement.requirement_id}",
        headers=headers,
    )
    assert get_response.status_code == status.HTTP_403_FORBIDDEN

    delete_response = await client_for_tests.request(
        "DELETE",
        "/requirements",
        json={"requirement_ids": [requirement.requirement_id]},
        headers=headers,
    )
    assert delete_response.status_code == status.HTTP_403_FORBIDDEN

    resume_response = await client_for_tests.post(
        "/resumes/text",
        json={
            "resume": "foreign resume",
            "requirement_id": requirement.requirement_id,
        },
        headers=headers,
    )
    assert resume_response.status_code == status.HTTP_403_FORBIDDEN

    async with test_session_factory() as session:
        assert await session.get(Requirement, requirement.requirement_id) is not None


async def test_list_requirements_pagination_and_isolation(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
):
    user = await create_user_fixture()
    other_user = await create_user_fixture()
    await create_requirement_fixture(user_id=user.user_id)
    await create_requirement_fixture(user_id=user.user_id)
    await create_requirement_fixture(user_id=other_user.user_id)

    page_response = await client_for_tests.get(
        "/requirements",
        params={"skip": 0, "limit": 1},
        headers=auth_headers(user.user_id, config_fix),
    )
    assert page_response.status_code == status.HTTP_200_OK
    page = PaginatedResponse[RequirementResponseDTO].model_validate(
        page_response.json()
    )
    assert page.total == 2
    assert len(page.items) == 1
    assert page.skip == 0
    assert page.limit == 1
    assert page.items[0].user_id == user.user_id

    second_response = await client_for_tests.get(
        "/requirements",
        params={"skip": 1, "limit": 1},
        headers=auth_headers(user.user_id, config_fix),
    )
    second_page = PaginatedResponse[RequirementResponseDTO].model_validate(
        second_response.json()
    )
    assert len(second_page.items) == 1
    assert second_page.items[0].requirement_id != page.items[0].requirement_id

    other_response = await client_for_tests.get(
        "/requirements",
        headers=auth_headers(other_user.user_id, config_fix),
    )
    other_page = PaginatedResponse[RequirementResponseDTO].model_validate(
        other_response.json()
    )
    assert other_page.total == 1
    assert other_page.items[0].user_id == other_user.user_id


async def test_get_requirement_detail(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)

    response = await client_for_tests.get(
        f"/requirements/{requirement.requirement_id}",
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    response_dto = RequirementResponseDTO.model_validate(response.json())
    assert response_dto.requirement_id == requirement.requirement_id
    assert response_dto.requirement == requirement.requirement


async def test_delete_requirements_cascades_and_publishes_event(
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
        "/requirements",
        json={"requirement_ids": [requirement.requirement_id]},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    response_dto = DeleteRequirementsResponseDTO.model_validate(response.json())
    assert response_dto.requirement_ids == [requirement.requirement_id]
    assert response_dto.resume_ids == [resume.resume_id]
    assert response_dto.processing_ids == [processing.processing_id]

    async with test_session_factory() as session:
        assert await session.get(Requirement, requirement.requirement_id) is None
        assert await session.get(
            type(resume), resume.resume_id
        ) is None
        assert await session.get(
            type(processing), processing.processing_id
        ) is None

        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.requirement_deleted
                )
            )
        ).scalar_one()
        event = RequirementDeletedEvent.model_validate(outbox_message.payload)
        assert event.requirement_ids == [requirement.requirement_id]
        assert event.resume_ids == [resume.resume_id]
        assert event.processing_ids == [processing.processing_id]
        assert event.user_id == user.user_id

    await dispatch_outbox()
    assert len(fake_kafka_producer.all_message) == 1
    assert fake_kafka_producer.all_message[0].topic == config_fix.kafka.requirement_deleted


async def test_delete_missing_requirement_returns_404_and_keeps_data(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
    test_session_factory,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)

    response = await client_for_tests.request(
        "DELETE",
        "/requirements",
        json={"requirement_ids": [requirement.requirement_id, 999999]},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    async with test_session_factory() as session:
        assert await session.get(Requirement, requirement.requirement_id) is not None
