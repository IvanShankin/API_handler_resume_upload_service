import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src.core.config import Config, create_config
from src.core.database.database import Base

logger = logging.getLogger(__name__)


async def create_database(config: Config | None = None) -> None:
    """Создает базу данных и таблицы, если они не существуют."""
    if config is None:
        config = create_config()

    admin_engine = create_async_engine(
        config.db_connection.postgres_server_url,
        isolation_level="AUTOCOMMIT",
    )
    try:
        async with admin_engine.connect() as conn:
            result = await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": config.env.db_name},
            )
            if result.scalar() != 1:
                logger.info(f"Database {config.env.db_name} not found. Creating...")
                await conn.execute(text(f'CREATE DATABASE "{config.env.db_name}"'))
                logger.info(f"Database {config.env.db_name} created successfully.")
            else:
                logger.info(f"Database {config.env.db_name} already exists.")
    except Exception as exc:
        logger.error(f"Error checking/creating database: {exc}")
        raise
    finally:
        await admin_engine.dispose()

    target_engine = create_async_engine(config.db_connection.sql_db_url)
    try:
        import src.modules.db_models  # noqa: F401

        async with target_engine.begin() as conn:
            logger.info("Verifying/creating tables via metadata...")
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables initialized successfully.")
    except Exception as exc:
        logger.error(f"Error creating database tables: {exc}")
        raise
    finally:
        await target_engine.dispose()
