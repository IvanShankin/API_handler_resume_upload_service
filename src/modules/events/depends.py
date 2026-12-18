from fastapi import Request

from src.modules.events.producer import EventProducer


def get_event_producer(request: Request) -> EventProducer:
    """Возвращает Kafka продюсер приложения."""
    return request.app.state.event_producer
