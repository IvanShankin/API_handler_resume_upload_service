from typing import List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exeptions.service_exc import InsertionErrorService, NoRightsService, ResourceNotFound, TooManyRunningProcesses, \
    ProcessingBlocked
from src.repository.database import ResumeRepository
from src.repository.database.processing import ProcessingRepository
from src.repository.redis.processing_cache import ProcessingCacheRepository
from src.schemas.kafka_data import NewProcessing, DeleteProcessing
from src.schemas.response import StartProcessingOut, DeleteProcessingResponse
from src.service.config.schemas import Config
from src.service.kafka import KafkaProducerService


class ProcessingService:

    def __init__(
        self,
        resume_repo: ResumeRepository,
        processing_repo: ProcessingRepository,
        processing_cache_repo: ProcessingCacheRepository,
        producer_service: KafkaProducerService,
        session_db: AsyncSession,
        config: Config,
    ):
        self.resume_repo = resume_repo
        self.processing_repo = processing_repo
        self.processing_cache_repo = processing_cache_repo
        self.producer_service = producer_service
        self.session_db = session_db
        self.conf = config

    def _check_rights(self, expected_user_id: int, current_user_id: int):
        """
        :raise NoRightsService: Если ожидаемый ID пользователя не совпал с текущим
        """
        if expected_user_id != current_user_id:
            raise NoRightsService()

    async def start_processing(
        self,
        resume_id: int,
        user_id: int
    ) -> StartProcessingOut:
        """
        :except ProcessingBlocked: Если пользователь превысил возможное количество одновременно запущенных обработок и попал в блок
        :except TooManyRunningProcesses: Если пользователь превысил возможное количество одновременно запущенных обработок и попал в блок
        :except ResourceNotFound: Если указанное резюме не найдено
        :except InsertionErrorService: Из-за любой ошибки с невозможностью вставить данные
        :except NoRightsService: Если у указанного резюме пользователь не является владельцем
        """
        if await self.processing_cache_repo.get_block(user_id):
            raise ProcessingBlocked()

        running_processing = await self.processing_cache_repo.get_running_processing(user_id)
        if running_processing > self.conf.rate_limit_start_processing_in_minutes:
            await self.processing_cache_repo.set_block(user_id)
            raise TooManyRunningProcesses()

        resumes = await self.resume_repo.get(resume_ids=[resume_id])
        if not resumes:
            raise ResourceNotFound()

        resume = resumes[0]
        self._check_rights(resume.user_id, user_id)

        try:
            tx_ctx = self.session_db.begin_nested() if self.session_db.in_transaction() else self.session_db.begin()

            async with tx_ctx:
                new_processing = await self.processing_repo.add(
                    resume_id=resume_id,
                    requirement_id=resume.requirement_id,
                    user_id=user_id,
                )

                # flush чтобы поймать IntegrityError здесь
                await self.session_db.flush()

            await self.session_db.commit()

        except IntegrityError as e:
            raise InsertionErrorService() from e

        processing_all = await self.processing_repo.get([new_processing.processing_id])
        processing = processing_all[0]

        await self.producer_service.send_new_processing(
            data=NewProcessing(
                processing_id=processing.processing_id,
                resume_id=processing.resume_id,
                requirement_id=processing.requirement_id,
                user_id=processing.user_id,
                resume=processing.resume.resume,
                requirement=processing.requirement.requirement,
            )
        )

        await self.processing_cache_repo.inc_running_processing(user_id)

        return StartProcessingOut(status='Processing started', processing_id=processing.processing_id)

    async def delete_processing(
        self,
        processing_ids: List[int],
        user_id: int,
        send_event: Optional[bool] = True
    ) -> DeleteProcessingResponse:
        """
        :param send_event: Если стоит True, то отправит соответствующие событие через kafka
        :raise ResourceNotFound: Если по указанным ID не найдены данные
        :raise NoRightsService: Если хотя бы у одной обработки указанный пользователь не является владельцем
        """

        processing = await self.processing_repo.get(processing_ids)
        if not processing:
            raise ResourceNotFound()

        processing_ids = []
        resume_ids = []
        for proc in processing:

            self._check_rights(proc.user_id, user_id)
            processing_ids.append(proc.processing_id)
            resume_ids.append(proc.resume_id)

        await self.processing_repo.delete(processing_ids)
        await self.session_db.commit()

        if send_event:
            await self.producer_service.send_delete_processing(
                data=DeleteProcessing(
                    processing_ids=processing_ids,
                    resume_ids=resume_ids
                )
            )

        return DeleteProcessingResponse(processing_ids=processing_ids)