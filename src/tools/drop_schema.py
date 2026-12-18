import asyncio

from sqlalchemy.ext.asyncio import create_async_engine

from src.core.config import create_config
from src.core.database.database import Base


async def main() -> None:
    import src.modules.db_models  # noqa: F401

    config = create_config()
    engine = create_async_engine(config.db_connection.sql_db_url)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
