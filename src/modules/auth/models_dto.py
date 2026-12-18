from typing import Optional

from pydantic import BaseModel


class AccessTokenPayloadDTO(BaseModel):
    sub: str
    exp: int
    iat: Optional[int] = None
