import pytest

from httpx import Response
from sqlalchemy import select

from src.schemas.request import ResumeRequest, StartProcessingRequest
from tests.helper_func import create_file
from src.database.models import Requirements, Resumes
from src.schemas.kafka_data import NewRequirement, NewResume, NewProcessing
from src.schemas.response import RequirementsOut, ResumeOut, StartProcessingOut
from src.service.config import set_config, get_config


class TestCreateRequirements:

    async def cheek_in_db_response(self, response: Response, requirements_content, session_db, replace_producer):
        requirements_out = RequirementsOut(**(response.json()))

        result_db = await session_db.execute(
            select(Requirements)
            .where(Requirements.requirement_id == requirements_out.requirement_id)
        )
        requirement_db: Requirements = result_db.scalar_one_or_none()

        assert requirement_db.requirement == requirements_content

        assert replace_producer.all_message
        data_kafka = NewRequirement.model_validate(replace_producer.all_message[0].value)

        assert data_kafka.requirement == requirements_content

    @pytest.mark.asyncio
    async def test_create_requirement_text(self, client_with_db, session_db, replace_producer, create_user):
        user, accesses_token = await create_user()
        requirements_content = 'это требования к резюме'

        response = await client_with_db.post(
            "/upload/create_requirement/text",
            json={'requirement': requirements_content},
            headers={"Authorization": f"Bearer {accesses_token}"}
        )

        assert response.status_code == 200
        await self.cheek_in_db_response(
            response=response,
            requirements_content=requirements_content,
            session_db=session_db,
            replace_producer=replace_producer,
        )

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        'extension, status_code',
        [
            ('.txt', 200),
            ('.pdf', 200),
            ('.docx', 200),
            ('.doc', 415),  # неподдерживаемый формат
        ]
    )
    async def test_create_requirement_file(
            self, extension, status_code, client_with_db, session_db, create_user, tmp_path, replace_producer
    ):
        user, accesses_token = await create_user()
        content = "тестовое заполнение файла с резюме"
        test_file_path = create_file(tmp_path, extension, content)

        with open(test_file_path, "rb") as f:
            response = await client_with_db.post(
                "/upload/create_requirement/file",
                files={"file": (test_file_path, f, "text/plain")},
                headers={"Authorization": f"Bearer {accesses_token}"}
            )

            if status_code == 200:
                assert response.status_code == status_code, f"json: {response.json()}"
                await self.cheek_in_db_response(
                    response=response,
                    requirements_content=content,
                    session_db=session_db,
                    replace_producer=replace_producer,
                )


            elif status_code == 400:
                assert response.status_code == status_code

    @pytest.mark.asyncio
    async def test_code_413(
        self, client_with_db, session_db, replace_producer, create_requirement, create_user, tmp_path
    ):

        user, accesses_token = await create_user()
        requirements_content = 'это требования к резюме'

        conf = get_config()
        conf.max_char_requirements = 1
        set_config(conf)

        response = await client_with_db.post(
            "/upload/create_requirement/text",
            json={'requirement': requirements_content},
            headers={"Authorization": f"Bearer {accesses_token}"}
        )
        assert response.status_code == 413
        assert not replace_producer.all_message

        test_file_path = create_file(tmp_path, ".txt", requirements_content)
        with open(test_file_path, "rb") as f:
            response = await client_with_db.post(
                "/upload/create_requirement/file",
                files={"file": (test_file_path, f, "text/plain")},
                headers={"Authorization": f"Bearer {accesses_token}"}
            )
            assert response.status_code == 413
            assert not replace_producer.all_message


class TestCreateResume:

    async def cheek_in_db_response(self, response: Response, resume_content: str, session_db, replace_producer):
        resume_out = ResumeOut(**(response.json()))

        result_db = await session_db.execute(
            select(Resumes)
            .where(Resumes.resume_id == resume_out.resume_id)
        )
        resume_db: Resumes = result_db.scalar_one_or_none()

        assert resume_db.resume == resume_content

        assert replace_producer.all_message
        data_kafka = NewResume.model_validate(replace_producer.all_message[0].value)

        assert data_kafka.resume == resume_content

    @pytest.mark.asyncio
    async def test_create_resume_text(
        self, client_with_db, session_db, replace_producer, create_requirement, create_user
    ):

        user, accesses_token = await create_user()
        requirement = await create_requirement(user_id=user.user_id)
        resume_content = 'это резюме'

        response = await client_with_db.post(
            "/upload/create_resume/text",
            json=ResumeRequest(
                resume=resume_content,
                requirement_id=requirement.requirement_id
            ).model_dump(),
            headers={"Authorization": f"Bearer {accesses_token}"}
        )

        assert response.status_code == 200
        await self.cheek_in_db_response(
            response=response,
            resume_content=resume_content,
            session_db=session_db,
            replace_producer=replace_producer,
        )

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        'extension, status_code',
        [
            ('.txt', 200),
            ('.pdf', 200),
            ('.docx', 200),
            ('.doc', 415),  # неподдерживаемый формат
        ]
    )
    async def test_create_resume_text_file(
        self, extension,
        status_code,
        client_with_db,
        session_db,
        create_user,
        create_requirement,
        tmp_path,
        replace_producer
    ):
        user, accesses_token = await create_user()
        requirement = await create_requirement(user_id=user.user_id)
        content = "тестовое заполнение файла с резюме"
        test_file_path = create_file(tmp_path, extension, content)

        with open(test_file_path, "rb") as f:
            response = await client_with_db.post(
                "/upload/create_resume/file",
                data={"requirement_id": requirement.requirement_id},
                files={"file": (test_file_path, f, "text/plain")},
                headers={"Authorization": f"Bearer {accesses_token}"}
            )

            if status_code == 200:
                assert response.status_code == status_code, f"json: {response.json()}"
                await self.cheek_in_db_response(
                    response=response,
                    resume_content=content,
                    session_db=session_db,
                    replace_producer=replace_producer,
                )


            elif status_code == 400:
                assert response.status_code == status_code

    async def test_code_413(
        self,
        client_with_db,
        session_db,
        replace_producer,
        create_user,
        create_requirement,
        tmp_path
    ):

        user, accesses_token = await create_user()
        requirement = await create_requirement(user_id=user.user_id)
        resume_content = "Данные о резюме"

        conf = get_config()
        conf.max_char_resume = 1
        set_config(conf)

        response = await client_with_db.post(
            "/upload/create_resume/text",
            json=ResumeRequest(
                resume=resume_content,
                requirement_id=requirement.requirement_id
            ).model_dump(),
            headers={"Authorization": f"Bearer {accesses_token}"}
        )
        assert response.status_code == 413
        assert not replace_producer.all_message

        test_file_path = create_file(tmp_path, ".pdf", resume_content)
        with open(test_file_path, "rb") as f:
            response = await client_with_db.post(
                "/upload/create_resume/file",
                data={"requirement_id": requirement.requirement_id},
                files={"file": (test_file_path, f, "text/plain")},
                headers={"Authorization": f"Bearer {accesses_token}"}
            )
            assert response.status_code == 413
            assert not replace_producer.all_message


class TestStartProcessing:

    @pytest.mark.asyncio
    async def test_code_200(
        self, client_with_db, session_db, processing_service_fix, replace_producer, create_user, create_resume
    ):
        user, accesses_token = await create_user()
        resume = await create_resume(user_id=user.user_id)

        response = await client_with_db.post(
            "/upload/start_processing",
            json=StartProcessingRequest(
                resume_id=resume.resume_id,
            ).model_dump(),
            headers={"Authorization": f"Bearer {accesses_token}"}
        )

        assert response.status_code == 200
        processing_out = StartProcessingOut(**(response.json()))

        running_processing = await processing_service_fix.processing_cache_repo.get_running_processing(user_id=user.user_id)
        assert running_processing == 1

        running_processing = await processing_service_fix.processing_repo.get([processing_out.processing_id])
        assert running_processing

        assert replace_producer.all_message
        data_kafka = NewProcessing.model_validate(replace_producer.all_message[0].value)

        assert data_kafka.processing_id == processing_out.processing_id

    @pytest.mark.asyncio
    async def test_code_block(
        self,
        client_with_db,
        session_db,
        processing_service_fix,
        replace_producer,
        create_user,
        create_resume,
        create_processing
    ):
        user, accesses_token = await create_user()
        resume = await create_resume(user_id=user.user_id)
        conf = get_config()

        # получаем блок
        for _ in range(conf.rate_limit_start_processing_in_minutes + 1):
            await create_processing(user.user_id)

        response = await client_with_db.post(
            "/upload/start_processing",
            json=StartProcessingRequest(
                resume_id=resume.resume_id,
            ).model_dump(),
            headers={"Authorization": f"Bearer {accesses_token}"}
        )

        assert response.status_code == 429
