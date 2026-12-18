import os
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.core.config.base import init_env


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class Config:
    def __init__(self, postscript_for_paths: Optional[str] = "") -> None:
        init_env()

        self.env: EnvConfig = EnvConfig.build()
        self.db_connection: DbConnectionConfig = DbConnectionConfig.build(self.env)
        self.redis: RedisConfig = RedisConfig.build(self.env)
        self.kafka: KafkaConfig = KafkaConfig.build(self.env)
        self.tokens: TokensConfig = TokensConfig.build()
        self.uploads: UploadConfig = UploadConfig.build()
        self.outbox: OutboxConfig = OutboxConfig.build()
        self.consumer: ConsumerConfig = ConsumerConfig.build()
        self.paths: PathsConfig = PathsConfig.build(postscript_for_paths)
        self.cors: CorsConfig = CorsConfig.build()


class EnvConfig(BaseModel):
    secret_key: str

    db_host: str
    db_port: str
    db_user: str
    db_password: str
    db_name: str

    redis_host: str
    redis_port: int
    redis_url: str

    kafka_bootstrap_servers: str

    mode: str

    @classmethod
    def build(cls) -> "EnvConfig":
        redis_host = os.environ.get("REDIS_HOST", "localhost")
        redis_port = _env_int("REDIS_PORT", 6379)
        mode = os.environ.get("MODE", "DEV").upper()

        return cls(
            secret_key=os.environ.get(
                "SECRET_KEY",
                "default_secret_key_change_me_in_production_32chars",
            ),
            db_host=os.environ.get("DB_HOST", "localhost"),
            db_port=str(os.environ.get("DB_PORT", "5432")),
            db_user=os.environ.get("DB_USER", "postgres"),
            db_password=os.environ.get("DB_PASSWORD", "123456789"),
            db_name=os.environ.get("DB_NAME", "api_handler_resume_upload_service"),
            redis_host=redis_host,
            redis_port=redis_port,
            redis_url=f"redis://{redis_host}:{redis_port}/0",
            kafka_bootstrap_servers=os.environ.get(
                "KAFKA_BOOTSTRAP_SERVERS",
                "localhost:9092",
            ),
            mode=mode,
        )


class DbConnectionConfig(BaseModel):
    postgres_server_url: str
    sql_db_url: str
    engine: AsyncEngine
    session_local: async_sessionmaker[AsyncSession]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @classmethod
    def build(cls, conf_env: EnvConfig) -> "DbConnectionConfig":
        sql_db_url = (
            f"postgresql+asyncpg://{conf_env.db_user}:{conf_env.db_password}@"
            f"{conf_env.db_host}:{conf_env.db_port}/{conf_env.db_name}"
        )
        postgres_server_url = (
            f"postgresql+asyncpg://{conf_env.db_user}:{conf_env.db_password}@"
            f"{conf_env.db_host}:{conf_env.db_port}/postgres"
        )
        engine = create_async_engine(
            sql_db_url,
            pool_pre_ping=True,
            pool_recycle=1800,
            pool_size=10,
            max_overflow=20,
            pool_timeout=30,
        )

        return cls(
            postgres_server_url=postgres_server_url,
            sql_db_url=sql_db_url,
            engine=engine,
            session_local=async_sessionmaker(
                bind=engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,
            ),
        )


class RedisConfig(BaseModel):
    host: str
    port: int
    url: str
    db: int = 0

    @classmethod
    def build(cls, conf_env: EnvConfig) -> "RedisConfig":
        return cls(
            host=conf_env.redis_host,
            port=conf_env.redis_port,
            url=conf_env.redis_url,
            db=0,
        )


class KafkaConfig(BaseModel):
    enabled: bool
    bootstrap_servers: str
    user_created: str
    requirement_created: str
    resume_created: str
    processing_requested: str
    processing_deleted: str
    resume_deleted: str
    requirement_deleted: str
    dead_letter: str
    all_topics: List[str]

    @classmethod
    def build(cls, conf_env: EnvConfig) -> "KafkaConfig":
        user_created = os.environ.get("TOPIC_USER_CREATED", "user.created")
        requirement_created = os.environ.get(
            "TOPIC_REQUIREMENT_CREATED", "requirement.created"
        )
        resume_created = os.environ.get("TOPIC_RESUME_CREATED", "resume.created")
        processing_requested = os.environ.get(
            "TOPIC_PROCESSING_REQUESTED", "processing.requested"
        )
        processing_deleted = os.environ.get(
            "TOPIC_PROCESSING_DELETED", "processing.deleted"
        )
        resume_deleted = os.environ.get("TOPIC_RESUME_DELETED", "resume.deleted")
        requirement_deleted = os.environ.get(
            "TOPIC_REQUIREMENT_DELETED", "requirement.deleted"
        )
        dead_letter = os.environ.get("TOPIC_DEAD_LETTER", "upload.dead_letter")

        all_topics = list(
            dict.fromkeys(
                [
                    user_created,
                    requirement_created,
                    resume_created,
                    processing_requested,
                    processing_deleted,
                    resume_deleted,
                    requirement_deleted,
                    dead_letter,
                ]
            )
        )

        return cls(
            enabled=_env_bool("KAFKA_ENABLED", True),
            bootstrap_servers=conf_env.kafka_bootstrap_servers,
            user_created=user_created,
            requirement_created=requirement_created,
            resume_created=resume_created,
            processing_requested=processing_requested,
            processing_deleted=processing_deleted,
            resume_deleted=resume_deleted,
            requirement_deleted=requirement_deleted,
            dead_letter=dead_letter,
            all_topics=all_topics,
        )


class TokensConfig(BaseModel):
    access_token_expire_minutes: int
    algorithm: str

    @classmethod
    def build(cls) -> "TokensConfig":
        return cls(
            access_token_expire_minutes=_env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 30),
            algorithm=os.environ.get("ALGORITHM", "HS256"),
        )


class UploadConfig(BaseModel):
    allowed_extensions: List[str]
    max_requirement_chars: int
    max_resume_chars: int
    max_file_size_bytes: int
    max_active_processing: int
    processing_block_seconds: int

    @classmethod
    def build(cls) -> "UploadConfig":
        raw_extensions = os.environ.get("ALLOWED_EXTENSIONS", ".txt,.docx,.pdf")
        extensions = []
        for extension in raw_extensions.split(","):
            clean = extension.strip().lower()
            if not clean:
                continue
            extensions.append(clean if clean.startswith(".") else f".{clean}")

        return cls(
            allowed_extensions=extensions or [".txt", ".docx", ".pdf"],
            max_requirement_chars=_env_int("MAX_REQUIREMENT_CHARS", 10_000),
            max_resume_chars=_env_int("MAX_RESUME_CHARS", 20_000),
            max_file_size_bytes=_env_int("MAX_FILE_SIZE_BYTES", 10_000_000),
            max_active_processing=_env_int("MAX_ACTIVE_PROCESSING", 3),
            processing_block_seconds=_env_int("PROCESSING_BLOCK_SECONDS", 30),
        )


class OutboxConfig(BaseModel):
    max_attempts: int
    batch_size: int
    poll_interval_seconds: float
    backoff_seconds: float

    @classmethod
    def build(cls) -> "OutboxConfig":
        return cls(
            max_attempts=_env_int("OUTBOX_MAX_ATTEMPTS", 10),
            batch_size=_env_int("OUTBOX_BATCH_SIZE", 100),
            poll_interval_seconds=_env_float("OUTBOX_POLL_INTERVAL_SECONDS", 1.0),
            backoff_seconds=_env_float("OUTBOX_BACKOFF_SECONDS", 2.0),
        )


class ConsumerConfig(BaseModel):
    group_id: str
    max_retries: int
    retry_backoff_seconds: float

    @classmethod
    def build(cls) -> "ConsumerConfig":
        return cls(
            group_id=os.environ.get("KAFKA_CONSUMER_GROUP", "upload-service-group"),
            max_retries=_env_int("KAFKA_CONSUMER_MAX_RETRIES", 3),
            retry_backoff_seconds=_env_float(
                "KAFKA_CONSUMER_RETRY_BACKOFF_SECONDS", 1.0
            ),
        )


class PathsConfig(BaseModel):
    base: Path
    media: Path
    log_dir: Path
    log_file: Path

    @classmethod
    def build(cls, postscript: Optional[str] = "") -> "PathsConfig":
        current = Path(__file__).resolve()
        base: Optional[Path] = None
        for candidate in current.parents:
            if (candidate / "docker-compose.yml").exists() and (
                candidate / "src"
            ).exists():
                base = candidate
                break
        if base is None:
            base = current.parents[3]

        media = base / f"media{postscript}"
        log_dir = media / "logs"
        log_file = log_dir / "upload_service.log"

        media.mkdir(exist_ok=True)
        log_dir.mkdir(exist_ok=True)

        return cls(
            base=base,
            media=media,
            log_dir=log_dir,
            log_file=log_file,
        )


class CorsConfig(BaseModel):
    allow_origins: List[str]
    allow_origin_regex: Optional[str] = None
    allow_credentials: bool = True
    allow_methods: List[str] = ["*"]
    allow_headers: List[str] = ["*"]
    expose_headers: List[str] = ["*"]

    @classmethod
    def build(cls) -> "CorsConfig":
        default_origins = [
            "http://localhost",
            "http://localhost:3000",
            "http://localhost:5173",
            "http://localhost:8000",
            "http://localhost:8001",
            "http://localhost:8080",
            "http://127.0.0.1",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:8000",
            "http://127.0.0.1:8001",
        ]
        env_origins = os.getenv("CORS_ORIGINS")
        origins = (
            [origin.strip() for origin in env_origins.split(",") if origin.strip()]
            if env_origins
            else default_origins
        )
        origin_regex = os.getenv(
            "CORS_ORIGIN_REGEX",
            r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        )
        return cls(
            allow_origins=origins,
            allow_origin_regex=origin_regex,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["*"],
        )


def create_config(postscript_for_paths: Optional[str] = "") -> Config:
    return Config(postscript_for_paths=postscript_for_paths)
