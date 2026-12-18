import pytest
from fastapi import status
from sqlalchemy import func, select

from src.modules.base.orm_dto import PaginatedResponse
from src.modules.events.models import OutboxMessage
from src.modules.events.models_dto import ResumeCreatedEvent, ResumeDeletedEvent
from src.modules.requirements.models import Requirement
from src.modules.resumes.models import Resume
from src.modules.resumes.models_dto import (
    DeleteResumeResponseDTO,
    ResumeResponseDTO,
)
from tests.helpers.functions import auth_headers, make_docx_bytes, make_txt_bytes
from tests.modules.requirements.fixtures.models_dto import (
    CreateRequirementFixtureDTO,
)


async def test_create_resume_text_and_publish_outbox(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
    test_session_factory,
    dispatch_outbox,
    fake_kafka_producer,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(
        CreateRequirementFixtureDTO(
            user_id=user.user_id,
            requirement="requirement text",
        )
    )
    content = "Резюме: Python-разработчик, 5 лет опыта"

    response = await client_for_tests.post(
        "/resumes/text",
        json={
            "resume": content,
            "requirement_id": requirement.requirement_id,
        },
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_201_CREATED
    response_dto = ResumeResponseDTO.model_validate(response.json())
    assert response_dto.user_id == user.user_id
    assert response_dto.requirement_id == requirement.requirement_id
    assert response_dto.resume == content

    async with test_session_factory() as session:
        resume_db = await session.get(Resume, response_dto.resume_id)
        assert resume_db is not None
        assert resume_db.resume == content

        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.resume_created
                )
            )
        ).scalar_one()
        event = ResumeCreatedEvent.model_validate(outbox_message.payload)
        assert event.resume_id == response_dto.resume_id
        assert event.requirement_id == requirement.requirement_id
        assert event.resume == content

    await dispatch_outbox()
    assert len(fake_kafka_producer.all_message) == 1
    assert fake_kafka_producer.all_message[0].topic == config_fix.kafka.resume_created


async def test_create_resume_requires_owned_requirement(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
):
    owner = await create_user_fixture()
    stranger = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=owner.user_id)

    response = await client_for_tests.post(
        "/resumes/text",
        json={"resume": "resume", "requirement_id": requirement.requirement_id},
        headers=auth_headers(stranger.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


async def test_create_resume_with_missing_requirement_returns_404(
    client_for_tests,
    create_user_fixture,
    config_fix,
):
    user = await create_user_fixture()

    response = await client_for_tests.post(
        "/resumes/text",
        json={"resume": "resume", "requirement_id": 999999},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND


async def test_create_resume_too_many_characters(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
    test_session_factory,
    monkeypatch,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    monkeypatch.setattr(config_fix.uploads, "max_resume_chars", 5)

    response = await client_for_tests.post(
        "/resumes/text",
        json={"resume": "long resume text", "requirement_id": requirement.requirement_id},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_413_CONTENT_TOO_LARGE
    async with test_session_factory() as session:
        outbox_count = await session.scalar(
            select(func.count()).select_from(OutboxMessage)
        )
        assert outbox_count == 0


@pytest.mark.parametrize(
    "filename, builder",
    [
        ("resume.txt", make_txt_bytes),
        ("resume.docx", make_docx_bytes),
    ],
)
async def test_create_resume_from_file(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
    filename,
    builder,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)
    content = "resume file content"

    response = await client_for_tests.post(
        "/resumes/file",
        data={"requirement_id": requirement.requirement_id},
        files={"file": (filename, builder(content), "application/octet-stream")},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_201_CREATED
    response_dto = ResumeResponseDTO.model_validate(response.json())
    assert content in response_dto.resume


async def test_create_resume_file_validation_errors(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    config_fix,
):
    user = await create_user_fixture()
    requirement = await create_requirement_fixture(user_id=user.user_id)

    unupported = await client_for_tests.post(
        "/resumes/file",
        data={"requirement_id": requirement.requirement_id},
        files={"file": ("resume.doc", b"legacy", "application/msword")},
        headers=auth_headers(user.user_id, config_fix),
    )
    assert unupported.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    corrupted = await client_for_tests.post(
        "/resumes/file",
        data={"requirement_id": requirement.requirement_id},
        files={"file": ("resume.docx", b"not a docx", "application/octet-stream")},
        headers=auth_headers(user.user_id, config_fix),
    )
    assert corrupted.status_code == status.HTTP_400_BAD_REQUEST


async def test_list_resumes_with_requirement_filter(
    client_for_tests,
    create_user_fixture,
    create_requirement_fixture,
    create_resume_fixture,
    config_fix,
):
    user = await create_user_fixture()
    requirement_one = await create_requirement_fixture(user_id=user.user_id)
    requirement_two = await create_requirement_fixture(user_id=user.user_id)
    resume_one = await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement_one.requirement_id,
    )
    await create_resume_fixture(
        user_id=user.user_id,
        requirement_id=requirement_two.requirement_id,
    )

    response = await client_for_tests.get(
        "/resumes",
        params={"requirement_id": requirement_one.requirement_id},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    page = PaginatedResponse[ResumeResponseDTO].model_validate(response.json())
    assert page.total == 1
    assert page.items[0].resume_id == resume_one.resume_id

    all_response = await client_for_tests.get(
        "/resumes",
        headers=auth_headers(user.user_id, config_fix),
    )
    all_page = PaginatedResponse[ResumeResponseDTO].model_validate(
        all_response.json()
    )
    assert all_page.total == 2


async def test_resume_access_is_owner_only(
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

    headers = auth_headers(stranger.user_id, config_fix)
    detail_response = await client_for_tests.get(
        f"/resumes/{resume.resume_id}",
        headers=headers,
    )
    assert detail_response.status_code == status.HTTP_403_FORBIDDEN

    delete_response = await client_for_tests.request(
        "DELETE",
        "/resumes",
        json={"resume_ids": [resume.resume_id]},
        headers=headers,
    )
    assert delete_response.status_code == status.HTTP_403_FORBIDDEN


async def test_delete_resume_cascades_processing_and_publishes_event(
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
        "/resumes",
        json={"resume_ids": [resume.resume_id]},
        headers=auth_headers(user.user_id, config_fix),
    )

    assert response.status_code == status.HTTP_200_OK
    response_dto = DeleteResumeResponseDTO.model_validate(response.json())
    assert response_dto.resume_ids == [resume.resume_id]
    assert response_dto.processing_ids == [processing.processing_id]

    async with test_session_factory() as session:
        assert await session.get(Resume, resume.resume_id) is None
        assert await session.get(type(processing), processing.processing_id) is None
        assert await session.get(
            Requirement, requirement.requirement_id
        ) is not None

        outbox_message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.resume_deleted
                )
            )
        ).scalar_one()
        event = ResumeDeletedEvent.model_validate(outbox_message.payload)
        assert event.resume_ids == [resume.resume_id]
        assert event.processing_ids == [processing.processing_id]
        assert event.requirement_ids == [requirement.requirement_id]

    await dispatch_outbox()
    assert len(fake_kafka_producer.all_message) == 1
