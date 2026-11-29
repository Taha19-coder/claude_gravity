from fastapi import APIRouter

from core.config import settings

router = APIRouter()


@router.get("")
async def get_settings():
    return {
        "default_token_budget": settings.DEFAULT_TOKEN_BUDGET,
        "default_cost_budget": settings.DEFAULT_COST_BUDGET,
        "default_max_retries": settings.DEFAULT_MAX_RETRIES,
        "workspace_root": settings.WORKSPACE_ROOT,
        "log_root": settings.LOG_ROOT,
        "api_host": settings.API_HOST,
        "api_port": settings.API_PORT,
        "web_port": settings.WEB_PORT,
    }
