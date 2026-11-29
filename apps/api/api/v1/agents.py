from fastapi import APIRouter

router = APIRouter()


@router.get("/status")
async def get_agents_status():
    return {
        "claude": {"status": "available", "role": "planner"},
        "antigravity": {"status": "available", "role": "developer"},
        "muse": {"status": "unavailable", "role": "reviewer", "reason": "SDK not configured"},
    }
