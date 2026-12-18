import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from slowapi.middleware import SlowAPIMiddleware

from src.core.config import Config, create_config
from src.core.database.creating import create_database
from src.core.rate_limit import limiter
from src.modules.api.exception_handler import register_exception_handlers
from src.modules.events.admin_client import (
    init_admin_client,
    shutdown_admin_client,
)
from src.modules.events.consumer import KafkaEventConsumer
from src.modules.events.producer import EventProducer
from src.modules.events.service import (
    DomainEventConsumerService,
    OutboxDispatcherService,
)
from src.modules.events.topic_manager import check_exists_topic
from src.modules.events.worker import OutboxWorker
from src.modules.health.views import router as health_router
from src.modules.legacy.views import router as legacy_router
from src.modules.processing.views import router as processing_router
from src.modules.requirements.views import router as requirements_router
from src.modules.resumes.views import router as resumes_router
from src.tools.logger import setup_logging

logger = logging.getLogger(__name__)

_app: Optional[FastAPI] = None


def _include_middlewares(app: FastAPI, config: Config) -> FastAPI:
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors.allow_origins,
        allow_origin_regex=config.cors.allow_origin_regex,
        allow_credentials=config.cors.allow_credentials,
        allow_methods=config.cors.allow_methods,
        allow_headers=config.cors.allow_headers,
        expose_headers=config.cors.expose_headers,
    )
    return app


def _include_routers(app: FastAPI) -> FastAPI:
    app.include_router(requirements_router)
    app.include_router(resumes_router)
    app.include_router(processing_router)
    app.include_router(health_router)
    app.include_router(legacy_router)
    return app


@asynccontextmanager
async def lifespan(app: FastAPI):
    config: Config = app.state.config
    setup_logging(config.paths.log_file)
    logger.info(f"Starting Upload Service in mode '{config.env.mode}'...")

    if getattr(app.state, "redis", None) is None:
        app.state.redis = Redis.from_url(
            config.env.redis_url,
            decode_responses=True,
        )

    try:
        await create_database(config)
    except Exception as exc:
        logger.warning(f"Database initialization warning: {exc}")

    if config.kafka.enabled:
        if getattr(app.state, "event_producer", None) is None:
            app.state.event_producer = EventProducer(config=config)

        producer: EventProducer = app.state.event_producer
        try:
            await producer.start()
        except Exception as exc:
            logger.warning(f"Kafka producer is not available at startup: {exc}")

        try:
            await init_admin_client(config)
            await check_exists_topic(config.kafka.all_topics)
        except Exception as exc:
            logger.warning(f"Kafka topics initialization warning: {exc}")

        if getattr(app.state, "outbox_worker", None) is None:
            dispatcher = OutboxDispatcherService(
                config=config,
                producer=producer,
                session_factory=config.db_connection.session_local,
            )
            app.state.outbox_worker = OutboxWorker(
                dispatcher=dispatcher,
                poll_interval_seconds=config.outbox.poll_interval_seconds,
            )
            await app.state.outbox_worker.start()

        if getattr(app.state, "event_consumer", None) is None:
            consumer_service = DomainEventConsumerService(
                config=config,
                session_factory=config.db_connection.session_local,
            )
            app.state.event_consumer = KafkaEventConsumer(
                config=config,
                handler=consumer_service.handle,
                producer=producer,
            )
            await app.state.event_consumer.start()
    else:
        logger.info("Kafka integration is disabled (KAFKA_ENABLED=false).")
        app.state.event_producer = None

    logger.info("Upload Service initialized successfully and ready to accept requests.")

    yield

    logger.info("Shutting down Upload Service...")

    consumer = getattr(app.state, "event_consumer", None)
    if consumer is not None:
        await consumer.stop()

    worker = getattr(app.state, "outbox_worker", None)
    if worker is not None:
        await worker.stop()

    producer = getattr(app.state, "event_producer", None)
    if producer is not None:
        await producer.stop()

    await shutdown_admin_client()

    redis_client = getattr(app.state, "redis", None)
    if redis_client is not None:
        try:
            await redis_client.aclose()
        except Exception as exc:
            logger.warning(f"Error closing Redis: {exc}")

    logger.info("Upload Service shutdown complete.")


def init_fastapi_app(config: Optional[Config] = None) -> FastAPI:
    global _app
    if config is None:
        config = create_config()

    is_prod = config.env.mode.upper() in ("PROD", "PRODUCTION")
    app = FastAPI(
        title="Upload Service",
        description=(
            "Сервис приёма резюме и требований: извлечение текста из документов, "
            "ownership-проверки, transactional outbox, надёжная доставка событий "
            "в Kafka и идемпотентный consumer."
        ),
        version="2.0.0",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    app.state.config = config
    app.state.limiter = limiter
    app.state.session_factory = config.db_connection.session_local
    app.state.redis = None
    app.state.event_producer = None
    app.state.outbox_worker = None
    app.state.event_consumer = None

    register_exception_handlers(app=app)
    _include_middlewares(app=app, config=config)
    _include_routers(app=app)

    _app = app
    return app


def get_app() -> FastAPI:
    global _app
    if _app is None:
        _app = init_fastapi_app()
    return _app
