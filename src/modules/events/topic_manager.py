import logging
from typing import List

from aiokafka.admin import NewTopic

from src.modules.events.admin_client import get_admin_client

logger = logging.getLogger(__name__)


async def create_topic(
    topic_name: str,
    num_partitions: int = 1,
    replication_factor: int = 1,
) -> None:
    admin = get_admin_client()
    if admin is None:
        logger.warning(f"Admin client unavailable, skipping creation of topic: {topic_name}")
        return

    try:
        topic = NewTopic(
            name=topic_name,
            num_partitions=num_partitions,
            replication_factor=replication_factor,
        )
        await admin.create_topics([topic])
        logger.info(f"Kafka topic created: {topic_name}")
    except Exception as exc:
        if "already exists" in str(exc).lower():
            logger.info(f"Kafka topic already exists: {topic_name}")
        else:
            logger.warning(f"Kafka topic creation error for '{topic_name}': {exc}")


async def check_exists_topic(topics_name: List[str]) -> None:
    """Проверяет наличие топиков Kafka, при отсутствии — создает."""
    admin = get_admin_client()
    if admin is None:
        logger.warning("Admin client unavailable, skipping topic verification.")
        return

    try:
        metadata = await admin.list_topics()
        for topic in topics_name:
            if topic not in metadata:
                await create_topic(topic)
            else:
                logger.info(f"Kafka topic verified: {topic}")
    except Exception as exc:
        logger.warning(f"Error checking Kafka topics: {exc}")
