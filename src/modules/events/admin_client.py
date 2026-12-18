import logging
import socket
from typing import Optional

from aiokafka.admin import AIOKafkaAdminClient

from src.core.config import Config

logger = logging.getLogger(__name__)

_admin_client: Optional[AIOKafkaAdminClient] = None


async def init_admin_client(config: Config) -> Optional[AIOKafkaAdminClient]:
    global _admin_client
    if _admin_client is None:
        try:
            _admin_client = AIOKafkaAdminClient(
                bootstrap_servers=config.kafka.bootstrap_servers,
                client_id=f"admin-{socket.gethostname()}",
            )
            await _admin_client.start()
            logger.info("Kafka AdminClient started.")
        except Exception as exc:
            logger.warning(f"Failed to start Kafka AdminClient: {exc}")
            _admin_client = None
    return _admin_client


def set_admin_client(admin: Optional[AIOKafkaAdminClient]) -> None:
    global _admin_client
    _admin_client = admin


def get_admin_client() -> Optional[AIOKafkaAdminClient]:
    return _admin_client


async def shutdown_admin_client() -> None:
    global _admin_client
    if _admin_client:
        try:
            await _admin_client.close()
            logger.info("Kafka AdminClient shut down.")
        except Exception as exc:
            logger.warning(f"Error closing Kafka AdminClient: {exc}")
        finally:
            _admin_client = None
