import os
import platform

from datetime import datetime, UTC, timedelta
from pathlib import Path
from typing import Type, Optional, List, Any
from dateutil.parser import parse
from jose import jwt
from orjson import orjson
from schemas import ProducerMessage
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from docx import Document

from src.infrastructure.kafka import ProducerKafka
from src.service.config import get_config
from src.service.utils.logger import get_logger


class FakeAdminClient:
    def __init__(self):
        pass

    async def list_topics(self):
        conf = get_config()
        return [conf.kafka_topics.all_topics]


class KafkaTestProducer(ProducerKafka):
    """
    Async helper для тестов.
    """
    def __init__(self,):
        super().__init__(
            config=get_config(),
            logger=get_logger()
        )
        self.all_message: List[ProducerMessage] = []

    async def send_message(
        self,
        topic: str,
        value: dict | str | bytes,
        key: Any = None,
    ):
        """Сохранит все """
        self.all_message.append(
            ProducerMessage(topic=topic, key=key, value=value)
        )

    async def start(self):
        pass

    async def stop(self):
        pass


class FakeKafkaMessage:
    def __init__(
        self,
        data: dict,
        topic: str = "test_topic",
        key: Optional[str] = None,
        partition: int = 0,
        offset: int = 0,
    ) -> None:
        self.topic: str = topic
        self.partition: int = partition
        self.offset: int = offset

        self.key: Optional[bytes] = (
            key.encode("utf-8") if key is not None else None
        )

        self.value: bytes = orjson.dumps(data)


def create_accesses_token(user_id: int) -> str:
    conf = get_config()

    to_encode = {"sub": str(user_id)}.copy()

    # Установка времени истечения токена
    expire = datetime.now(UTC) + timedelta(minutes=conf.tokens.access_token_expire_minutes)
    to_encode.update({"exp": expire})

    return jwt.encode(
        to_encode,
        conf.env.secret_key,
        algorithm=conf.tokens.algorithm
    )


def comparison_models(Expected: Type | dict, Actual: Type | dict, keys_not_checked: list = []):
    """Сравнивает две модели БД"""
    if not isinstance(Expected, dict):
        Expected: dict = Expected.to_dict()
    if not isinstance(Actual, dict):
        Actual: dict = Actual.to_dict()

    if not Actual:
        return False

    for key in Expected.keys():
        if not key in keys_not_checked:
            # если ожидаемый результат должен быть датой, и актуальный является не датой
            if isinstance(Expected[key], datetime) and not isinstance(Actual[key], datetime):
                assert Expected[key] == parse(Actual[key])
            elif isinstance(Expected[key], dict) and isinstance(Actual[key], dict):
                comparison_models(Expected[key], Actual[key])
            else:
                if not Expected[key] == Actual[key]:
                    get_logger().info(f"ключ '{key}' не совпал")
                    return False

        return True


def _get_pdf_font():
    if platform.system() == 'Windows':
        try:
            # Путь к Arial на Windows
            font_path = os.path.join(os.environ['WINDIR'], 'Fonts', 'arial.ttf')
            pdfmetrics.registerFont(TTFont('ArialUnicode', font_path))
            return "ArialUnicode"
        except:
            return "Helvetica"
    else:
        try:
            # Для Linux/CI используем DejaVu
            pdfmetrics.registerFont(TTFont('DejaVuSans', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
            return "DejaVuSans"
        except:
            return "Helvetica"

def create_file(tmp_path: str | Path, extension: str, content: str = 'это тестовые данные') -> str:
    """
    Создаст файл и заполнит его `content`. Поддерживаемые форматы: `.txt`, `.pdf`, `.docx`, `.doc`.
    :param tmp_path: Путь к временной директории
    :param extension: расширение файла
    :param content: содержимое файла
    :return: путь к файлу
    """
    test_file_path = f"{tmp_path}/test_file" + extension

    if extension == '.txt':
        with open(test_file_path, "w", encoding="utf-8") as f:
            f.write(content)
    elif extension == '.pdf':
        font_name = _get_pdf_font()
        c = canvas.Canvas(test_file_path, pagesize=letter)
        c.setFont(font_name, 12)  # Используем Unicode-шрифт
        c.drawString(100, 750, content)
        c.save()
    elif extension == '.docx':
        doc = Document()  # Создаем новый документ
        doc.add_paragraph(content)  # Добавляем абзац
        doc.save(test_file_path)
    elif extension == '.doc':
        doc = Document()  # Создаем новый документ
        doc.add_heading('Мой документ Word', level=1)
        doc.add_paragraph(content)
        doc.save(test_file_path)

    return test_file_path