from worker.celery_app import celery_app


@celery_app.task
def health_check():
    return {"status": "ok"}
