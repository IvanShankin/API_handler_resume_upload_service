from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Resumes
from src.exeptions.service_exc import InsertionErrorService, NoRightsService, ResourceNotFound, InvalidFileFormat, \
    TooManyCharacters, EmptyFileException
from src.repository.database import RequirementRepository, ProcessingRepository
from src.repository.database.resume import ResumeRepository
from src.schemas.kafka_data import NewResume, DeleteResumes
from src.schemas.response import IsDeleteOut, DeleteResumeResponse
from src.service.config.schemas import Config
from src.service.kafka import KafkaProducerService
from src.service.processing import ProcessingService
from src.service.utils.extract_text import extract_text_from_file


class ResumeService:

    def __init__(
        self,
        requirement_repo: RequirementRepository,
        resume_repo: ResumeRepository,
        processing_service: ProcessingService,
        producer_service: KafkaProducerService,
        session_db: AsyncSession,
        config: Config,
    ):
        self.requirement_repo = requirement_repo
        self.processing_service = processing_service
        self.resume_repo = resume_repo
        self.producer_service = producer_service
        self.session_db = session_db
        self.conf = config

    def _check_rights(self, expected_user_id: int, current_user_id: int):
        """
        :raise NoRightsService: Если ожидаемый ID пользователя не совпал с текущим
        """
        if expected_user_id != current_user_id:
            raise NoRightsService()

    async def create_resume(
        self,
        requirement_id: int,
        user_id: int,
        resume: str
    ) -> Resumes:
        """
        :except ResourceNotFound: Если требования не найдены
        :except InsertionErrorService: Из-за невозможности вставить данные
        :except NoRightsService: Если у указанного требования пользователь не является владельцем
        :except TooManyCharacters: Если слишком много символов у резюме
        """

        if len(resume) > self.conf.max_char_resume:
            raise TooManyCharacters(self.conf.max_char_resume)

        requirements = await self.requirement_repo.get(requirement_ids=[requirement_id])
        if not requirements:
            raise ResourceNotFound()

        requirement = requirements[0]
        self._check_rights(requirement.user_id, user_id)

        try:
            tx_ctx = self.session_db.begin_nested() if self.session_db.in_transaction() else self.session_db.begin()

            async with tx_ctx:
                resume = await self.resume_repo.add(
                    requirement_id=requirement_id,
                    user_id=user_id,
                    resume=resume,
                )

                # flush чтобы поймать IntegrityError здесь
                await self.session_db.flush()

            await self.session_db.commit()

        except IntegrityError as e:
            raise InsertionErrorService() from e

        await self.producer_service.send_new_resume(
            data=NewResume.model_validate(resume)
        )

        return resume

    async def create_resume_through_file(
        self,
        file: UploadFile,
        requirement_id: int,
        user_id: int,
    ) -> Resumes:
        """
        :except InvalidFileFormat: Если недопустимый формат файла
        :except TooManyCharacters: Если слишком много символов у резюме
        :except EmptyFileException: Если файл пустой
        :except ResourceNotFound: Если требования не найдены
        :except InsertionErrorService: Из-за невозможности вставить данные
        :except NoRightsService: Если у указанного требования пользователь не является владельцем
        :except CorruptedFile: Повреждённый файл
        """

        file_ext = Path(file.filename).suffix.lower()

        if file_ext not in self.conf.allow_extensions:
            raise InvalidFileFormat(self.conf.allow_extensions)

        resume = await extract_text_from_file(file, file_ext)

        if len(resume) == 0:
            raise EmptyFileException(file.filename)

        return await self.create_resume(
            requirement_id=requirement_id,
            user_id=user_id,
            resume=resume,
        )

    async def delete_resume(
        self,
        resume_ids: List[int],
        user_id: int,
        send_event: Optional[bool] = True
    ) -> DeleteResumeResponse:
        """
        :param send_event: Если стоит True, то отправит соответствующие событие через kafka
        :raise ResourceNotFound: Если по указанным ID не найдены данные
        :raise NoRightsService: Если хотя бы у одного резюме указанный пользователь не является владельцем
        """
        resumes = await self.resume_repo.get(resume_ids)
        if not resumes:
            raise ResourceNotFound()

        requirement_ids = []
        resume_ids = []
        processing_ids = []
        for res in resumes:
            self._check_rights(res.user_id, user_id)

            requirement_ids.append(res.requirement_id)
            resume_ids.append(res.resume_id)
            if res.processing:
                processing_ids.append(res.processing.processing_id)

        if processing_ids:
            await self.processing_service.delete_processing(processing_ids, user_id, send_event=False)

        await self.resume_repo.delete_resume(resume_ids=resume_ids)
        await self.session_db.commit()

        if send_event:
            await self.producer_service.send_delete_resumes(
                data=DeleteResumes(
                    resume_ids=resume_ids,
                    processing_ids=processing_ids,
                    requirement_ids=requirement_ids,
                )
            )
            print("Отправили событие")
        else:
            print("НЕ отправили событие")

        return DeleteResumeResponse(resume_ids=resume_ids, processing_ids=processing_ids)


