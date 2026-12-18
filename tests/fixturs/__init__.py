from tests.fixturs.fixtures import (
    app_fastapi,
    client_for_tests,
    config_fix,
    dispatch_outbox,
    fake_kafka_producer,
    fake_redis_client,
    session_db,
    test_engine,
    test_session_factory,
)
from tests.modules.processing.fixtures import create_processing_fixture
from tests.modules.requirements.fixtures import create_requirement_fixture
from tests.modules.resumes.fixtures import create_resume_fixture
from tests.modules.users.fixtures import create_user_fixture

__all__ = [
    "app_fastapi",
    "client_for_tests",
    "config_fix",
    "dispatch_outbox",
    "fake_kafka_producer",
    "fake_redis_client",
    "session_db",
    "test_engine",
    "test_session_factory",
    "create_user_fixture",
    "create_requirement_fixture",
    "create_resume_fixture",
    "create_processing_fixture",
]
