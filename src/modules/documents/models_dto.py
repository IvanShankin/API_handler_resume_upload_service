from pydantic import BaseModel


class DocumentTextDTO(BaseModel):
    filename: str
    extension: str
    text: str
