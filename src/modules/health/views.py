from fastapi import APIRouter, Depends, Response, status

from src.modules.health.depends import get_health_service
from src.modules.health.models_dto import HealthResponseDTO, ReadinessResponseDTO
from src.modules.health.service import HealthService

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def health_check(
    health_service: HealthService = Depends(get_health_service),
) -> HealthResponseDTO:
    return await health_service.live()


@router.get(
    "/ready",
    response_model=ReadinessResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def ready_check(
    response: Response,
    health_service: HealthService = Depends(get_health_service),
) -> ReadinessResponseDTO:
    result = await health_service.ready()
    if result.status != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
