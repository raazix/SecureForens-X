# Async Processing V2

## Overview
FastAPI is excellent for handling concurrent I/O, but it is not designed to run multi-hour, CPU/IO-bound forensic scans within its request lifecycle. Processing massive forensic images (e.g., 500GB+ E01 files) necessitates an asynchronous Worker Architecture.

## Architecture Pattern
```text
[Frontend] -> (REST API) -> [FastAPI Backend] -> (Job Queue) -> [Redis / RabbitMQ]
                                                                        |
                                                                        v
[PostgreSQL] <- (Status/Metadata) <- [Forensic Worker(s)] <- (Consume Job)
```

## Evaluated Technologies

### 1. Celery + Redis
- **Pros:** Industry standard, highly robust, supports complex workflows (chains, chords).
- **Cons:** Heavy dependency footprint, complex configuration, steep learning curve.

### 2. RQ (Redis Queue)
- **Pros:** Extremely lightweight, natively Pythonic, simple to setup and monitor.
- **Cons:** Less robust than Celery for complex routing, requires Redis.

### 3. Dramatiq
- **Pros:** Modern alternative to Celery, reliable, supports Redis/RabbitMQ, built-in retries.
- **Cons:** Smaller community than Celery.

## Selected Strategy: Celery
Despite its weight, **Celery** is selected for V2 because forensic processing often requires:
- **Task Revocation:** The ability to cleanly abort a 10-hour scan.
- **Workflow Routing:** Pipelining tasks (e.g., `Acquire Image` -> `Scan Filesystem` -> `Carve Fragments` -> `Generate Report`).
- **Distributed Scaling:** Easily spinning up heavy CPU-bound workers on isolated compute nodes away from the API servers.

## Implementation Plan
1. Stand up a Redis container in `docker-compose.yml`.
2. Introduce a `worker.py` entrypoint.
3. Decouple `scanner.py` and `reconstruction.py` from synchronous route calls.
4. Update `app/api/routes/scan_jobs.py` to enqueue a Celery task and return a `202 Accepted` with the Job ID.
5. Provide a WebSocket or polling endpoint for the frontend to receive real-time job metrics.
