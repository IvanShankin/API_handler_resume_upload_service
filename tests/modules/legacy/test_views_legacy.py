from fastapi import status

from src.modules.legacy.models_dto import (
    LegacyDeleteProcessingResponseDTO,
    LegacyDeleteRequirementsResponseDTO,
    LegacyDeleteResumeResponseDTO,
    LegacyRequirementResponseDTO,
    LegacyResumeResponseDTO,
    LegacyStartProcessingResponseDTO,
)
from tests.helpers.functions import auth_headers, make_txt_bytes


async def test_legacy_full_api_flow(
    client_for_tests,
    create_user_fixture,
    config_fix,
):
    user = await create_user_fixture()
    headers = auth_headers(user.user_id, config_fix)

    requirement_response = await client_for_tests.post(
        "/create_requirement/text",
        json={"requirement": "legacy requirement"},
        headers=headers,
    )
    assert requirement_response.status_code == status.HTTP_200_OK
    requirement_dto = LegacyRequirementResponseDTO.model_validate(
        requirement_response.json()
    )
    assert set(requirement_response.json()) == {
        "requirement_id",
        "user_id",
        "requirement",
    }

    resume_response = await client_for_tests.post(
        "/create_resume/text",
        json={
            "resume": "legacy resume",
            "requirement_id": requirement_dto.requirement_id,
        },
        headers=headers,
    )
    assert resume_response.status_code == status.HTTP_200_OK
    resume_dto = LegacyResumeResponseDTO.model_validate(resume_response.json())
    assert set(resume_response.json()) == {
        "resume_id",
        "user_id",
        "requirement_id",
        "resume",
    }

    start_response = await client_for_tests.post(
        "/start_processing",
        json={"resume_id": resume_dto.resume_id},
        headers=headers,
    )
    assert start_response.status_code == status.HTTP_200_OK
    start_dto = LegacyStartProcessingResponseDTO.model_validate(
        start_response.json()
    )
    assert set(start_response.json()) == {"processing_id", "status"}
    assert start_dto.status == "Processing started"

    delete_processing_response = await client_for_tests.request(
        "DELETE",
        "/delete_processing",
        json={"processing_ids": [start_dto.processing_id]},
        headers=headers,
    )
    assert delete_processing_response.status_code == status.HTTP_200_OK
    delete_processing_dto = LegacyDeleteProcessingResponseDTO.model_validate(
        delete_processing_response.json()
    )
    assert delete_processing_dto.processing_ids == [start_dto.processing_id]

    delete_resume_response = await client_for_tests.request(
        "DELETE",
        "/delete_resumes",
        json={"resume_ids": [resume_dto.resume_id]},
        headers=headers,
    )
    assert delete_resume_response.status_code == status.HTTP_200_OK
    delete_resume_dto = LegacyDeleteResumeResponseDTO.model_validate(
        delete_resume_response.json()
    )
    assert delete_resume_dto.resume_ids == [resume_dto.resume_id]

    delete_requirement_response = await client_for_tests.request(
        "DELETE",
        "/delete_requirements",
        json={"requirement_ids": [requirement_dto.requirement_id]},
        headers=headers,
    )
    assert delete_requirement_response.status_code == status.HTTP_200_OK
    delete_requirement_dto = LegacyDeleteRequirementsResponseDTO.model_validate(
        delete_requirement_response.json()
    )
    assert delete_requirement_dto.requirement_ids == [
        requirement_dto.requirement_id
    ]


async def test_legacy_file_routes(
    client_for_tests,
    create_user_fixture,
    config_fix,
):
    user = await create_user_fixture()
    headers = auth_headers(user.user_id, config_fix)

    requirement_response = await client_for_tests.post(
        "/create_requirement/file",
        files={
            "file": (
                "requirement.txt",
                make_txt_bytes("legacy file requirement"),
                "text/plain",
            )
        },
        headers=headers,
    )
    assert requirement_response.status_code == status.HTTP_200_OK
    requirement_dto = LegacyRequirementResponseDTO.model_validate(
        requirement_response.json()
    )

    resume_response = await client_for_tests.post(
        "/create_resume/file",
        data={"requirement_id": requirement_dto.requirement_id},
        files={
            "file": (
                "resume.txt",
                make_txt_bytes("legacy file resume"),
                "text/plain",
            )
        },
        headers=headers,
    )
    assert resume_response.status_code == status.HTTP_200_OK
    resume_dto = LegacyResumeResponseDTO.model_validate(resume_response.json())
    assert "legacy file resume" in resume_dto.resume
