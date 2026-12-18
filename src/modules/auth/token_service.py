from jose import JWTError, jwt

from src.core.config import Config
from src.modules.auth.exception import InvalidJWTToken
from src.modules.auth.models_dto import AccessTokenPayloadDTO


class TokenService:
    def __init__(self, config: Config):
        self.config = config

    def decode_access_token(self, token: str) -> int:
        """
        Проверяет подпись и срок действия access-токена, выпущенного auth service.
        Возвращает user_id из claim `sub`.
        """
        try:
            payload = jwt.decode(
                token,
                self.config.env.secret_key,
                algorithms=[self.config.tokens.algorithm],
                options={"verify_exp": True},
            )
            token_payload = AccessTokenPayloadDTO.model_validate(payload)
            return int(token_payload.sub)
        except (JWTError, ValueError, TypeError) as exc:
            raise InvalidJWTToken() from exc
