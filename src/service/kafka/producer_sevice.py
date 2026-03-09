from logging import Logger

from src.infrastructure.kafka import ProducerKafka
from src.schemas.kafka_data import NewProcessing, NewResume, NewRequirement, DeleteProcessing, DeleteResumes, \
    DeleteRequirements
from src.service.config.schemas import Config


class KafkaProducerService:

    def __init__(
        self,
        producer: ProducerKafka,
        config: Config,
        logger: Logger,
    ):
        self.conf = config
        self.logger = logger
        self.producer = producer

    async def send_new_processing(self, data: NewProcessing) -> None:
        await self.producer.send_message(
            topic=self.conf.kafka_topics.processing_created,
            value=data.model_dump()
        )

    async def send_new_resume(self, data: NewResume) -> None:
        await self.producer.send_message(
            topic=self.conf.kafka_topics.resume_created,
            value=data.model_dump()
        )

    async def send_new_requirement(self, data: NewRequirement) -> None:
        await self.producer.send_message(
            topic=self.conf.kafka_topics.requirements_created,
            value=data.model_dump()
        )

    async def send_delete_processing(self, data: DeleteProcessing) -> None:
        await self.producer.send_message(
            topic=self.conf.kafka_topics.processing_deleted,
            value=data.model_dump()
        )

    async def send_delete_resumes(self, data: DeleteResumes) -> None:
        await self.producer.send_message(
            topic=self.conf.kafka_topics.resumes_deleted,
            value=data.model_dump()
        )

    async def send_delete_requirements(self, data: DeleteRequirements) -> None:
        await self.producer.send_message(
            topic=self.conf.kafka_topics.requirements_deleted,
            value=data.model_dump()
        )

