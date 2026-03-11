from pathlib import Path
from sqlite3 import IntegrityError
from typing import List

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Requirements
from src.exeptions.service_exc import NoRightsService, ResourceNotFound, InvalidFileFormat, \
    TooManyCharacters, EmptyFileException, InsertionErrorService
from src.repository.database.requirement import RequirementRepository
from src.schemas.kafka_data import NewRequirement, DeleteRequirements
from src.schemas.response import DeleteRequirementsResponse
from src.service.config.schemas import Config
from src.service.kafka import KafkaProducerService
from src.service.resumes.resumes_service import ResumeService
from src.service.utils.extract_text import extract_text_from_file


class RequirementService:

    def __init__(
        self,
        resume_service: ResumeService,
        requirement_repo: RequirementRepository,
        producer_service: KafkaProducerService,
        session_db: AsyncSession,
        config: Config,
    ):
        self.resume_service = resume_service
        self.requirement_repo = requirement_repo

        self.producer_service = producer_service
        self.session_db = session_db
        self.conf = config

    def _check_rights(self, expected_user_id: int, current_user_id: int):
        """
        :raise NoRightsService: Если ожидаемый ID пользователя не совпал с текущим
        """
        if expected_user_id != current_user_id:
            raise NoRightsService()

    async def create_requirement(
        self,
        user_id: int,
        requirement: str
    ) -> Requirements:
        """
        :except InsertionErrorService: Из-за Ошибки вставки
        :except TooManyCharacters: Если слишком много символов
        """
        if len(requirement) > self.conf.max_char_requirements:
            raise TooManyCharacters(self.conf.max_char_requirements)

        try:
            tx_ctx = self.session_db.begin_nested() if self.session_db.in_transaction() else self.session_db.begin()

            async with tx_ctx:
                requirement_result = await self.requirement_repo.add(
                    user_id=user_id,
                    requirements=requirement,
                )

                # flush чтобы поймать IntegrityError здесь
                await self.session_db.flush()

            await self.session_db.commit()

        except IntegrityError as e:
            raise InsertionErrorService() from e

        await self.producer_service.send_new_requirement(
            data=NewRequirement.model_validate(requirement_result)
        )

        return requirement_result

    async def create_requirement_through_file(
        self,
        file: UploadFile,
        user_id: int,
    ) -> Requirements:
        """
        :except InvalidFileFormat: Если недопустимый формат файла
        :except TooManyCharacters: Если слишком много символов
        :except EmptyFileException: Если файл пустой
        :except IDAlreadyExists: Из-за существования указанного ID
        :except CorruptedFile: Повреждённый файл
        """

        file_ext = Path(file.filename).suffix.lower()

        if file_ext not in self.conf.allow_extensions:
            raise InvalidFileFormat(self.conf.allow_extensions)

        requirement = await extract_text_from_file(file, file_ext)

        if len(requirement) == 0:
            raise EmptyFileException(file.filename)

        return await self.create_requirement(
            user_id=user_id,
            requirement=requirement,
        )

    async def delete_requirement(
        self,
        requirement_ids: List[int],
        user_id: int
    ) -> DeleteRequirementsResponse:
        """
        :raise ResourceNotFound: Если по указанным ID не найдены данные
        :raise NoRightsService: Если хотя бы у одного резюме указанный пользователь не является владельцем
        """
        requirements = await self.requirement_repo.get(requirement_ids)
        if not requirements:
            raise ResourceNotFound()

        requirement_ids = []
        for req in requirements:
            self._check_rights(req.user_id, user_id)

            requirement_ids.append(req.requirement_id)

        processing_ids = []
        resume_ids = await self.resume_service.resume_repo.get_resume_ids_by_requirements(
            requirement_ids=requirement_ids
        )
        if resume_ids:
            result_delete_resume = await self.resume_service.delete_resume(resume_ids, user_id, send_event=False)
            processing_ids = result_delete_resume.processing_ids

        await self.requirement_repo.delete(requirement_ids=requirement_ids)
        await self.session_db.commit()

        await self.producer_service.send_delete_requirements(
            data=DeleteRequirements(
                resume_ids=resume_ids,
                processing_ids=processing_ids,
                requirement_ids=requirement_ids,
                user_id=user_id
            )
        )

        return DeleteRequirementsResponse(
            resume_ids=resume_ids,
            processing_ids=processing_ids,
            requirement_ids=requirement_ids
        )