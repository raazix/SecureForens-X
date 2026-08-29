# Async Processing Implementation

## Current Architecture
The original SIH baseline executed forensic scans synchronously within the FastAPI request cycle.
`React -> FastAPI (run_scan blocks) -> PostgreSQL -> React`

## Current Bottleneck
Multi-gigabyte file scanning caused the FastAPI event loop to block, leading to timeouts, UI freezing, and memory exhaustion under concurrent loads.

## New Architecture
The V2 implementation introduces an asynchronous worker queue.
`React -> FastAPI -> POST to Redis Queue -> HTTP 202 -> React Polls`
`Celery Worker -> Consumes Redis Queue -> Executes Scan -> Updates PostgreSQL`

## Failure Model
1. **Worker Crash**: Tasks acknowledge late (`acks_late=True`) and reject on worker loss (`task_reject_on_worker_lost=True`). If a worker dies mid-scan, Celery safely redelivers the task to another worker.
2. **Redis Failure**: If Redis dies, FastAPI returns a 500 infrastructure error. The scan job status transitions to `FAILED` in the database, allowing the user to retry when infrastructure recovers.
3. **Database Failure**: Transient DB errors during execution trigger a Celery task retry. If maximum retries are exceeded, the job transitions to `FAILED`.

## Retry Model
- **Transient Failures** (e.g., Redis timeout, connection drops): Automatically retried up to `CELERY_MAX_RETRIES` with exponential backoff.
- **Deterministic Failures** (e.g., evidence integrity hash mismatch, unsafe path detection, missing evidence): Immediate hard failure. No retry is attempted.

## State Machine
- `CREATED`: Job initialized in DB.
- `QUEUED`: Pushed to Redis broker.
- `RUNNING`: Worker started task.
- `HASHING_SOURCE`: Worker calculating pre-scan hash.
- `SCANNING`: Worker performing signature carving.
- `CLASSIFYING`: Worker parsing candidates.
- `HASHING_OUTPUTS`: Worker calculating post-scan hash.
- `COMPLETED`: Safe completion.
- `FAILED`: Terminal failure.
- `RETRYING`: Transient failure, waiting for next attempt.

## Security Model
- **Task Arguments**: Celery tasks accept ONLY database IDs (`scan_job_id`). Arbitrary filesystem paths are never passed over the message broker, preventing path traversal via message queue injection.
- **Path Revalidation**: The worker re-runs `is_safe_evidence_path()` before execution, ensuring the target hasn't been symlinked or swapped since the original request.
- **Audit Logging**: Every stage transition logs cryptographically secure `AUDIT` events identical to the V1 system.
