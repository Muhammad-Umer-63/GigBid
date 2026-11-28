"""Synthetic portfolio excerpt. This fixture is indexed as text."""

from celery import Celery

worker = Celery("parcel_dispatch", broker="redis://localhost:6379/0")

# The full fictional project used a persistent outbox to enforce unique dispatch keys.
@worker.task(autoretry_for=(TimeoutError,), retry_backoff=True, max_retries=4)
def notify_parcel(parcel_id: str, delivery_key: str) -> dict[str, str]:
    # Illustrative payload construction only.
    return {"parcel_id": parcel_id, "idempotency_key": delivery_key}
