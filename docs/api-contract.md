# API Contract - SecureForens-X

This document outlines the API design and contract implemented in Phase 3.

## Overview
- **Base URL:** `/api`
- **Content-Type:** `application/json`
- **Authentication:** Not required in this phase.
- **Pagination:** Simple pagination using `?page=1&page_size=20` (max size 100).
- **Error Handling:** Standard HTTP status codes (400, 404, 409, 422, 500). Detailed validation errors are provided by FastAPI.

## Endpoints

### Health
- **`GET /health`** (or `/api/health`)
  - **Purpose:** Verifies backend connectivity and database availability.
  - **Response:** `{"status": "ok", "service": "...", "phase": "3", "database": "ok"}`
  - **Codes:** 200 OK, 500 Internal Server Error (if disconnected)

---

### Devices
- **`GET /api/devices`**
  - **Purpose:** List all recorded devices.
  - **Filters:** `serial_number`, `device_type`, `risk_level`
  - **Response:** Array of `DeviceResponse` objects.

- **`GET /api/devices/{device_id}`**
  - **Purpose:** Retrieve details for a specific device by its internal UUID.

- **`POST /api/devices`**
  - **Purpose:** Register a new device metadata record.
  - **Request:** `DeviceCreate` (requires `device_id` string).
  - **Codes:** 200 OK (created), 422 (validation error, e.g. missing fields).

---

### Forensic Cases
- **`GET /api/cases`**
  - **Purpose:** List forensic cases.
  - **Filters:** `status`
  - **Response:** Array of `ForensicCaseResponse` objects.

- **`GET /api/cases/{case_id}`**
  - **Purpose:** Retrieve details for a specific forensic case.

- **`POST /api/cases`**
  - **Purpose:** Create a new forensic case.
  - **Request:** `ForensicCaseCreate` (requires `case_id` string, `name` string; optional `device_id`).
  - **Validation:** If `device_id` is provided, it must reference a valid device UUID. (Returns 422 if invalid).

---

### Evidence
- **`GET /api/evidence`**
  - **Purpose:** List evidence records.
  - **Filters:** `case_id`, `device_id`

- **`GET /api/evidence/{evidence_id}`**
  - **Purpose:** Retrieve a specific evidence record.

- **`POST /api/evidence`**
  - **Purpose:** Register evidence associated with a case.
  - **Request:** `EvidenceCreate` (requires valid `case_id` UUID).
  - **Validation:** Must reference a valid `case_id`. Returns 422 if invalid.

---

### Scan Jobs
- **`GET /api/scan-jobs`**
  - **Purpose:** List scan job configurations and statuses.
  - **Filters:** `evidence_id`, `status`

- **`GET /api/scan-jobs/{scan_job_id}`**
  - **Purpose:** Retrieve details for a specific scan job.

- **`POST /api/scan-jobs`**
  - **Purpose:** Create a new scan job entry. Sets status to `CREATED`. No scanning occurs yet.
  - **Request:** `ScanJobCreate` (requires valid `evidence_id` UUID, and `scan_job_id` string).
  - **Validation:** Must reference a valid `evidence_id`.

---

### Recovered Files
- **`GET /api/recovered-files`**
  - **Purpose:** List recovered forensic artifacts metadata.
  - **Filters:** `scan_job_id`, `case_id`, `file_type`

- **`GET /api/recovered-files/{recovered_file_id}`**
  - **Purpose:** Retrieve metadata for a specific recovered file.

---

### Sanitization Jobs
- **`GET /api/sanitization-jobs`**
  - **Purpose:** List sanitization jobs.
  - **Filters:** `device_id`, `status` (operation_status)

- **`GET /api/sanitization-jobs/{job_id}`**
  - **Purpose:** Retrieve a specific sanitization job.

- **`POST /api/sanitization-jobs`**
  - **Purpose:** Create a sanitization job record. Initial state is `CREATED`.
  - **Request:** `SanitizationJobCreate` (requires valid `device_id` UUID).

---

### Verification Results
- **`GET /api/verification`**
  - **Purpose:** List verification results across all operations.

- **`GET /api/verification/{verification_id}`**
  - **Purpose:** Retrieve a specific verification result.

---

### Audit Logs
- **`GET /api/audit`**
  - **Purpose:** List immutable audit events.

- **`GET /api/audit/{audit_id}`**
  - **Purpose:** Retrieve a specific audit log event.

---

### Certificates
- **`GET /api/certificates`**
  - **Purpose:** List sanitization certificates.

- **`GET /api/certificates/{certificate_id}`**
  - **Purpose:** Retrieve a specific certificate record.
