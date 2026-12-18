from datetime import UTC, datetime

from fastapi import status
from sqlalchemy import func, select

from src.modules.events.consumer import KafkaEventConsumer
from src.modules.events.exception import EventPublishError
from src.modules.events.models import OutboxMessage, OutboxStatus, ProcessedMessage
from src.modules.events.service import (
    DomainEventConsumerService,
    OutboxDispatcherService,
)
from src.modules.users.models import User
from tests.helpers.fake_services import FakeKafkaMessage, KafkaTestProducer
from tests.helpers.functions import auth_headers


class AlwaysFailProducer(KafkaTestProducer):
    async def send_message(
        self,
        topic: str,
        value,
        key=None,
        headers=None,
    ) -> None:
        raise EventPublishError("kafka is unavailable")


async def test_outbox_dispatch_is_idempotent(
    client_for_tests,
    create_user_fixture,
    config_fix,
    test_session_factory,
    dispatch_outbox,
    fake_kafka_producer,
):
    user = await create_user_fixture()
    response = await client_for_tests.post(
        "/requirements/text",
        json={"requirement": "outbox test"},
        headers=auth_headers(user.user_id, config_fix),
    )
    assert response.status_code == status.HTTP_201_CREATED

    first_dispatch = await dispatch_outbox()
    assert first_dispatch == 1
    assert len(fake_kafka_producer.all_message) == 1

    second_dispatch = await dispatch_outbox()
    assert second_dispatch == 0
    assert len(fake_kafka_producer.all_message) == 1

    async with test_session_factory() as session:
        message = (
            await session.execute(
                select(OutboxMessage).where(
                    OutboxMessage.topic == config_fix.kafka.requirement_created
                )
            )
        ).scalar_one()
        assert message.status == OutboxStatus.PUBLISHED
        assert message.attempts == 1


async def test_outbox_retries_and_marks_message_failed(
    client_for_tests,
    create_user_fixture,
    config_fix,
    test_session_factory,
    monkeypatch,
):
    user = await create_user_fixture()
    response = await client_for_tests.post(
        "/requirements/text",
        json={"requirement": "outbox retry test"},
        headers=auth_headers(user.user_id, config_fix),
    )
    assert response.status_code == status.HTTP_201_CREATED

    monkeypatch.setattr(config_fix.outbox, "max_attempts", 2)
    monkeypatch.setattr(config_fix.outbox, "backoff_seconds", 0.0)

    failing_producer = AlwaysFailProducer(config=config_fix)
    dispatcher = OutboxDispatcherService(
        config=config_fix,
        producer=failing_producer,
        session_factory=test_session_factory,
    )

    await dispatcher.dispatch_once()
    async with test_session_factory() as session:
        message = (
            await session.execute(select(OutboxMessage))
        ).scalar_one()
        assert message.status == OutboxStatus.PENDING
        assert message.attempts == 1
        assert message.last_error
        assert message.published_at is None

    await dispatcher.dispatch_once()
    async with test_session_factory() as session:
        message = (
            await session.execute(select(OutboxMessage))
        ).scalar_one()
        assert message.status == OutboxStatus.FAILED
        assert message.attempts == 2
        assert "kafka is unavailable" in (message.last_error or "")
        assert message.published_at is None
    assert not failing_producer.all_message


async def test_consumer_creates_user_and_is_idempotent(
    config_fix,
    test_session_factory,
):
    service = DomainEventConsumerService(
        config=config_fix,
        session_factory=test_session_factory,
    )
    user_id = 4242
    event_data = {
        "user_id": user_id,
        "username": "first@example.com",
        "full_name": "First User",
        "created_at": datetime.now(UTC).isoformat(),
    }
    message = FakeKafkaMessage(
        event_data,
        topic=config_fix.kafka.user_created,
        key=str(user_id),
        offset=1,
    )

    await service.handle(message)
    await service.handle(message)  # повторная доставка того же сообщения

    async with test_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        assert user.username == "first@example.com"
        assert user.full_name == "First User"
        processed_count = await session.scalar(
            select(func.count()).select_from(ProcessedMessage)
        )
        assert processed_count == 1

        processed = await session.get(
            ProcessedMessage,
            f"{config_fix.kafka.user_created}:0:1",
        )
        assert processed is not None

    updated_event = {
        **event_data,
        "username": "updated@example.com",
    }
    new_message = FakeKafkaMessage(
        updated_event,
        topic=config_fix.kafka.user_created,
        key=str(user_id),
        offset=2,
    )
    await service.handle(new_message)

    async with test_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        assert user.username == "updated@example.com"
        processed_count = await session.scalar(
            select(func.count()).select_from(ProcessedMessage)
        )
        assert processed_count == 2


async def test_consumer_retries_handler(
    config_fix,
    fake_kafka_producer,
    monkeypatch,
):
    monkeypatch.setattr(config_fix.consumer, "max_retries", 2)
    monkeypatch.setattr(config_fix.consumer, "retry_backoff_seconds", 0.0)

    attempts = 0

    async def handler(message):
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise RuntimeError("transient error")

    commit_calls = 0

    async def commit():
        nonlocal commit_calls
        commit_calls += 1

    consumer = KafkaEventConsumer(
        config=config_fix,
        handler=handler,
        producer=fake_kafka_producer,
    )
    message = FakeKafkaMessage(
        {"user_id": 1},
        topic=config_fix.kafka.user_created,
        offset=10,
    )

    await consumer.process_record(message, commit=commit)

    assert attempts == 2
    assert commit_calls == 1
    assert not fake_kafka_producer.all_message


async def test_consumer_sends_poison_message_to_dlq(
    config_fix,
    fake_kafka_producer,
    monkeypatch,
):
    monkeypatch.setattr(config_fix.consumer, "max_retries", 2)
    monkeypatch.setattr(config_fix.consumer, "retry_backoff_seconds", 0.0)

    async def handler(message):
        raise RuntimeError("bad event")

    commit_calls = 0

    async def commit():
        nonlocal commit_calls
        commit_calls += 1

    consumer = KafkaEventConsumer(
        config=config_fix,
        handler=handler,
        producer=fake_kafka_producer,
    )
    message = FakeKafkaMessage(
        {"broken": True},
        topic=config_fix.kafka.user_created,
        key="broken-key",
        offset=11,
    )

    await consumer.process_record(message, commit=commit)

    assert commit_calls == 1
    assert len(fake_kafka_producer.all_message) == 1
    dlq_message = fake_kafka_producer.all_message[0]
    assert dlq_message.topic == config_fix.kafka.dead_letter
    assert dlq_message.key == "broken-key"
    assert dlq_message.value["original_topic"] == config_fix.kafka.user_created
    assert dlq_message.value["original_offset"] == 11
    assert dlq_message.value["attempts"] == 2
    assert "bad event" in dlq_message.value["error"]
