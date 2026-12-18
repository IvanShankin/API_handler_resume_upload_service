import asyncio

from src.core.config import create_config
from src.core.database.creating import create_database


async def main() -> None:
    config = create_config()
    await create_database(config)


if __name__ == "__main__":
    asyncio.run(main())
