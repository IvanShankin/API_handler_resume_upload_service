from src.modules.health.models_dto import HealthResponseDTO, ReadinessResponseDTO
from src.modules.health.service import HealthService
from tests.helpers.functions import auth_headers


class BrokenRedis:
    async def ping(self):
        raise ConnectionError("redis is unavailable")


async def test_health_endpoint(client_for_tests):
    response = await client_for_tests.get("/health")

    assert response.status_code == 200
    response_dto = HealthResponseDTO.model_validate(response.json())
    assert response_dto.status == "ok"
    assert response_dto.service == "upload_service"


async def test_ready_endpoint(client_for_tests):
    response = await client_for_tests.get("/ready")

    assert response.status_code == 200
    response_dto = ReadinessResponseDTO.model_validate(response.json())
    assert response_dto.status == "ready"
    assert response_dto.database == "connected"
    assert response_dto.redis == "connected"
    assert response_dto.kafka == "disabled"


async def test_ready_reports_kafka_connected(
    client_for_tests,
    config_fix,
    monkeypatch,
):
    monkeypatch.setattr(config_fix.kafka, "enabled", True)
    response = await client_for_tests.get("/ready")
    assert response.status_code == 200
    response_dto = ReadinessResponseDTO.model_validate(response.json())
    assert response_dto.kafka == "connected"


async def test_ready_service_is_not_ready_when_redis_fails(
    config_fix,
    test_session_factory,
):
    service = HealthService(
        config=config_fix,
        redis=BrokenRedis(),
        event_producer=None,
        session_factory=test_session_factory,
    )

    result = await service.ready()

    assert result.status == "not_ready"
    assert result.redis == "unavailable"
    assert result.database == "connected"


async def test_protected_endpoint_requires_valid_user(
    client_for_tests,
    create_user_fixture,
    config_fix,
):
    unknown_response = await client_for_tests.get(
        "/requirements",
        headers=auth_headers(999999, config_fix),
    )
    assert unknown_response.status_code == 401

    user = await create_user_fixture()
    valid_response = await client_for_tests.get(
        "/requirements",
        headers=auth_headers(user.user_id, config_fix),
    )
    assert valid_response.status_code == 200
