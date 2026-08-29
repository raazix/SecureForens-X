import os
from celery import Celery
from app.core.config import settings

# Initialize Celery app
celery_app = Celery(
    "secureforens_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["worker.tasks", "worker.export_tasks"]
)

# Configuration for acknowledging tasks late and rejecting on worker lost
# This ensures that if a worker dies mid-execution, the task isn't marked as complete
# and is properly redelivered or handled.
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1, # Ensure we don't grab more than we can chew
)

if __name__ == "__main__":
    celery_app.start()
