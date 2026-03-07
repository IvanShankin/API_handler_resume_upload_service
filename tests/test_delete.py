import json
from typing import List

from src.database.models import Processing
from src.schemas.kafka_data import DeleteProcessing, DeleteResumes, DeleteRequirements
from src.schemas.request import DeleteProcessingRequest, DeleteResumeRequest, DeleteRequirementsRequest
from src.schemas.response import DeleteResumeResponse, DeleteRequirementsResponse


async def test_delete_processing(
    client_with_db, session_db, processing_service_fix, replace_producer, create_user, create_processing
):
    user, accesses_token = await create_user()
    processing = await create_processing(user.user_id)

    response = await client_with_db.request(
        "DELETE",
        "/upload/delete_processing",
        content=json.dumps(
            DeleteProcessingRequest(processing_ids=[processing.processing_id]).model_dump()
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {accesses_token}",
            "Content-Type": "application/json"
        }
    )

    assert response.status_code == 200, f"json: {response.json()}"

    processing_out = DeleteProcessingRequest(**response.json())
    assert processing_out.processing_ids[0] == processing.processing_id

    assert replace_producer.all_message
    data_kafka = DeleteProcessing.model_validate(replace_producer.all_message[0].value)
    assert data_kafka.processing_ids[0] == processing.processing_id

    assert not await processing_service_fix.processing_repo.get([processing.processing_id])


async def test_delete_resumes(
    client_with_db,
    session_db,
    processing_service_fix,
    resume_service_fix,
    replace_producer,
    create_user,
    create_processing
):
    user, accesses_token = await create_user()
    processing = await create_processing(user.user_id)

    response = await client_with_db.request(
        "DELETE",
        "/upload/delete_resumes",
        content=json.dumps(
            DeleteResumeRequest(resume_ids=[processing.resume_id]).model_dump()
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {accesses_token}",
            "Content-Type": "application/json"
        }
    )

    assert response.status_code == 200, f"json: {response.json()}"

    resume_out = DeleteResumeResponse(**response.json())
    assert resume_out.resume_ids[0] == processing.resume_id

    # DB
    assert not await processing_service_fix.processing_repo.get([processing.processing_id])
    assert not await resume_service_fix.resume_repo.get([processing.resume_id])

    # Kafka
    assert replace_producer.all_message
    assert len(replace_producer.all_message) == 1 # должно быть только одно событие

    data_kafka = DeleteResumes.model_validate(replace_producer.all_message[0].value)
    assert data_kafka.resume_ids[0] == processing.resume_id
    assert data_kafka.processing_ids[0] == processing.processing_id
    assert data_kafka.requirement_ids[0] == processing.requirement_id


async def test_delete_requirement(
    client_with_db,
    session_db,
    requirement_service_fix,
    processing_service_fix,
    resume_service_fix,
    replace_producer,
    create_user,
    create_processing,
    create_requirement,
):
    user, accesses_token = await create_user()

    processing_list: List[Processing] = []
    for i in range(10):
        processing = await create_processing(user.user_id)
        processing_list.append(processing)

    main_requirement = await create_requirement(user.user_id)
    for i in range(10):
        processing = await create_processing(user_id=user.user_id, requirement_id=main_requirement.requirement_id)
        processing_list.append(processing)

    requirement_ids = []
    resume_ids = []
    processing_ids = []
    for pro in processing_list:
        requirement_ids.append(pro.requirement_id)
        resume_ids.append(pro.resume_id)
        processing_ids.append(pro.processing_id)


    response = await client_with_db.request(
        "DELETE",
        "/upload/delete_requirements",
        content=json.dumps(
            DeleteRequirementsRequest(requirement_ids=requirement_ids).model_dump()
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {accesses_token}",
            "Content-Type": "application/json"
        }
    )

    assert response.status_code == 200, f"json: {response.json()}"

    requirement_out = DeleteRequirementsResponse(**response.json())
    for req_id in requirement_ids: assert req_id in requirement_out.requirement_ids

    # DB
    assert not await processing_service_fix.processing_repo.get(processing_ids)
    assert not await resume_service_fix.resume_repo.get(resume_ids)
    assert not await requirement_service_fix.requirement_repo.get(requirement_ids)

    # Kafka
    assert replace_producer.all_message
    assert len(replace_producer.all_message) == 1 # должно быть только одно событие

    data_kafka = DeleteRequirements.model_validate(replace_producer.all_message[0].value)
    for proc_id in processing_ids: assert proc_id in data_kafka.processing_ids
    for res_id in resume_ids: assert res_id in data_kafka.resume_ids
    for req_id in requirement_ids: assert req_id in data_kafka.requirement_ids
    assert data_kafka.user_id == user.user_id

