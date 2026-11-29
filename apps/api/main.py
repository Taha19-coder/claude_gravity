"""TwinForge FastAPI application."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from database.session import engine, Base
from api.v1 import projects, tasks, agents, verification, reviews, settings as settings_api, claude, workspaces, antigravity, muse
from security.middleware import SecurityMiddleware, RequestSizeMiddleware
from security.errors import register_error_handlers

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="TwinForge",
    description="AI Software Engineering Command Center",
    version="0.1.0",
)

# Register error handlers
register_error_handlers(app)

# Add security middleware
app.add_middleware(SecurityMiddleware)
app.add_middleware(RequestSizeMiddleware, max_size=10 * 1024 * 1024)  # 10MB

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(tasks.router, prefix="/api/tasks", tags=["tasks"])
app.include_router(agents.router, prefix="/api/agents", tags=["agents"])
app.include_router(verification.router, prefix="/api/tasks", tags=["verification"])
app.include_router(reviews.router, prefix="/api/tasks", tags=["reviews"])
app.include_router(settings_api.router, prefix="/api/settings", tags=["settings"])
app.include_router(claude.router, prefix="/api/tasks", tags=["claude"])
app.include_router(workspaces.router, prefix="/api/workspaces", tags=["workspaces"])
app.include_router(antigravity.router, prefix="/api/antigravity", tags=["antigravity"])
app.include_router(muse.router, prefix="/api/muse", tags=["muse"])


@app.get("/api/health")
async def health():
    return {"status": "healthy", "service": "twinforge"}
