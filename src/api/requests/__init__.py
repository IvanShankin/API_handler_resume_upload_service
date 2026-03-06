from fastapi import APIRouter

from src.api.requests.delete import router as router_delete
from src.api.requests.post import router as router_post


main_router = APIRouter()

main_router.include_router(router_delete)
main_router.include_router(router_post)