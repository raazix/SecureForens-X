# Investigation Intelligence Command Center

The Investigation Intelligence Command Center (Phase 29) introduces a deterministic, real-time operational layer over the existing SecureForens-X platform. It is designed for investigators, reviewers, and auditors to gain high-level insights without performing any destructive or mutating forensic operations.

## Architecture

The intelligence layer aggregates data deterministically from existing PostgreSQL records:
- **`app/core/investigation_intelligence.py`**: Performs optimized SQL aggregations (avoiding N+1 ORM queries).
- **`app/core/risk.py`**: An explainable, rule-based engine that evaluates cases and evidence, assigning consistent levels from `NORMAL` to `CRITICAL`.
- **`app/api/routes/intelligence.py`**: A secured API surface fully integrated with the `get_current_user_with_org` dependency to strictly enforce organizational boundaries.

## Endpoints

| Endpoint | Method | Role Requirements | Description |
|---|---|---|---|
| `/api/intelligence/overview` | `GET` | ADMIN, INVESTIGATOR, REVIEWER, AUDITOR | High-level organizational overview (cases, health, governance). |
| `/api/intelligence/cases` | `GET` | ADMIN, INVESTIGATOR, REVIEWER, AUDITOR | Detailed intelligence list for all cases. |
| `/api/intelligence/cases/{id}` | `GET` | ADMIN, INVESTIGATOR, REVIEWER, AUDITOR | Comprehensive intelligence for a specific case (including Risk Score). |
| `/api/intelligence/pending-actions` | `GET` | ADMIN, INVESTIGATOR, REVIEWER, AUDITOR | Queue of actionable items (e.g., Unverified Evidence). |
| `/api/intelligence/agents` | `GET` | ADMIN, INVESTIGATOR, AUDITOR | Health and status of registered DeviceAgents. |
| `/api/intelligence/audit` | `GET` | ADMIN, AUDITOR | Cryptographic Audit stream deterministically ordered by `sequence_number DESC`. |
| `/api/intelligence/health` | `GET` | ADMIN | General platform and database connectivity health. |

## Risk Engine

The Risk Engine operates entirely on existing database state. It assigns a base score of 0 and adds points based on critical conditions:
- **Integrity Failures** (+100 points, CRITICAL): Evidence acquisition failed cryptographic checks.
- **Failed Jobs** (+30 points per job, HIGH): Async processing tasks failed.
- **Stale Cases** (+10 points): Cases with no recent activity.
- **Pending Reviews** (+20 points): TPI or security reviews awaiting attention.

This approach guarantees that identical DB states always produce identical risk scores, maintaining strict determinism.

## Frontend Dashboard

The `frontend/src/App.jsx` application exposes an "Enterprise Command Center" tab. It features:
- **Real-time Polling**: 15-second interval updates for instantaneous visibility.
- **Actionable Queues**: Immediate surface of pending tasks.
- **Live Audit Stream**: Continuous monitoring of the cryptographic event chain.
