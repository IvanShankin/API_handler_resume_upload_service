from pydantic import BaseModel


class CreateProcessingFixtureDTO(BaseModel):
    user_id: int
    requirement_id: int
    resume_id: int
