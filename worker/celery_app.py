from celery import Celery
from apps.api.core.config import settings

celery_app = Celery(
    "twinforge",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["worker.tasks", "worker.orchestrate"],
)

celery_app.conf.task_acks_late = True
celery_app.conf.worker_prefetch_multiplier = 1
