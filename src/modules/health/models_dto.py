from pydantic import BaseModel


class HealthResponseDTO(BaseModel):
    status: str
    service: str
    version: str


class ReadinessResponseDTO(BaseModel):
    status: str
    database: str
    redis: str
    kafka: str
