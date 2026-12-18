from fastapi import Depends

from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.depends import get_uow
from src.modules.users.service import UsersService


def get_users_service(
    uow: IUnitOfWork = Depends(get_uow),
) -> UsersService:
    return UsersService(uow=uow)
