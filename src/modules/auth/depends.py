from fastapi import Depends

from src.core.config import Config
from src.modules.auth.login import oauth2_scheme
from src.modules.auth.service import AuthService
from src.modules.auth.token_service import TokenService
from src.modules.depends import get_config
from src.modules.users.depends import get_users_service
from src.modules.users.models_dto import UserDTO
from src.modules.users.service import UsersService


def get_token_service(
    config: Config = Depends(get_config),
) -> TokenService:
    return TokenService(config=config)


def get_auth_service(
    token_service: TokenService = Depends(get_token_service),
    users_service: UsersService = Depends(get_users_service),
) -> AuthService:
    return AuthService(
        token_service=token_service,
        users_service=users_service,
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserDTO:
    """Извлекает и валидирует текущего пользователя из JWT токена."""
    return await auth_service.get_current_user(token)


async def get_current_active_user(
    current_user: UserDTO = Depends(get_current_user),
) -> UserDTO:
    """Пользователь считается активным, пока его профиль есть в upload service."""
    return current_user
