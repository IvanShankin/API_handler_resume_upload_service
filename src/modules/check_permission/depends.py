from src.modules.check_permission.exception import PermissionDenied


def ensure_owner(owner_id: int, current_user_id: int) -> None:
    """
    Проверяет, что текущий пользователь является владельцем ресурса.
    Используется сервисами при операциях чтения и удаления сущностей.
    """
    if owner_id != current_user_id:
        raise PermissionDenied()
