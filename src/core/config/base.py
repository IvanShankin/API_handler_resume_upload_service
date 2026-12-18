import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


def init_env(env_file: Optional[str] = None) -> None:
    """Загружает переменные окружения из .env или .test.env."""
    if env_file:
        load_dotenv(dotenv_path=env_file, override=True)
        return

    mode = os.environ.get("MODE", "").upper()
    if mode == "TEST" or "pytest" in os.environ.get("_", ""):
        test_env_path = Path(".test.env")
        if test_env_path.exists():
            load_dotenv(dotenv_path=test_env_path, override=False)
            return

    load_dotenv(override=False)
