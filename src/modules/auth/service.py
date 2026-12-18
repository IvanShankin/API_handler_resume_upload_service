from src.modules.auth.exception import InvalidJWTToken
from src.modules.auth.token_service import TokenService
from src.modules.users.models_dto import UserDTO
from src.modules.users.service import UsersService


class AuthService:
    """Аутентификация входящих запросов по access-токену auth service."""

    def __init__(
        self,
        token_service: TokenService,
        users_service: UsersService,
    ):
        self.token_service = token_service
        self.users_service = users_service

    async def get_current_user(self, token: str) -> UserDTO:
        user_id = self.token_service.decode_access_token(token)
        user = await self.users_service.get_user_by_id(user_id)
        if user is None:
            raise InvalidJWTToken("User is not registered in upload service")
        return user
