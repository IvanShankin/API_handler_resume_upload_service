import logging
import random
import string
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any, Dict, List, Optional

import pymupdf as fitz
from dateutil.parser import parse
from docx import Document
from jose import jwt
from orjson import orjson
from pydantic import BaseModel

from src.core.config import Config
from src.core.database.database import Base

logger = logging.getLogger(__name__)


def _get_dict(obj: Any) -> Dict:
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, bytes):
        return orjson.loads(obj)
    if isinstance(obj, BaseModel):
        return obj.model_dump()
    if isinstance(obj, Base):
        return obj.to_dict()
    raise RuntimeError(f"Invalid format for object: {obj}")


def comparison_models(
    Expected: Any,
    Actual: Any,
    keys_not_checked: Optional[List[str]] = None,
) -> bool:
    """Сравнивает две модели или словаря на идентичность полей."""
    if keys_not_checked is None:
        keys_not_checked = []

    exp_dict = _get_dict(Expected)
    act_dict = _get_dict(Actual)

    if not act_dict:
        return False

    for key, exp_val in exp_dict.items():
        if key in keys_not_checked:
            continue
        if key not in act_dict:
            logger.info(f"Key '{key}' missing in Actual.")
            return False

        act_val = act_dict[key]
        if isinstance(exp_val, datetime) and not isinstance(act_val, datetime):
            if exp_val != parse(str(act_val)):
                return False
        elif isinstance(act_val, datetime) and not isinstance(exp_val, datetime):
            if parse(str(exp_val)) != act_val:
                return False
        elif isinstance(exp_val, dict) and isinstance(act_val, dict):
            if not comparison_models(exp_val, act_val, keys_not_checked):
                return False
        else:
            if hasattr(exp_val, "value"):
                exp_val = exp_val.value
            if hasattr(act_val, "value"):
                act_val = act_val.value
            if exp_val != act_val:
                logger.info(f"Mismatch for '{key}': {exp_val} != {act_val}")
                return False

    return True


def random_string(length: int = 10) -> str:
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


def create_access_token(user_id: int, config: Config) -> str:
    expire = datetime.now(UTC) + timedelta(
        minutes=config.tokens.access_token_expire_minutes
    )
    return jwt.encode(
        {"sub": str(user_id), "exp": expire},
        config.env.secret_key,
        algorithm=config.tokens.algorithm,
    )


def auth_headers(user_id: int, config: Config) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, config)}"}


def make_txt_bytes(content: str, encoding: str = "utf-8") -> bytes:
    return content.encode(encoding)


def make_docx_bytes(
    content: str,
    table: Optional[List[List[str]]] = None,
) -> bytes:
    document = Document()
    document.add_paragraph(content)
    if table:
        docx_table = document.add_table(
            rows=len(table),
            cols=len(table[0]) if table else 0,
        )
        for row_index, row in enumerate(table):
            for column_index, cell_value in enumerate(row):
                docx_table.cell(row_index, column_index).text = cell_value
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_pdf_bytes(content: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), content)
    data = document.tobytes()
    document.close()
    return data
