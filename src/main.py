import asyncio
import os
import sys
from pathlib import Path

import uvicorn

# Позволяет запускать файл как `python src/main.py` без ручного PYTHONPATH.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modules.api.app import init_fastapi_app

app = init_fastapi_app()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


async def main() -> None:
    uvicorn.run(
        "src.main:app",
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8001")),
        reload=_env_bool("UVICORN_RELOAD", False),
    )


if __name__ == "__main__":
    asyncio.run(main())
