# Provenance Model

Every important object in the system must be traceable.

## Forensic Provenance Chain
`device_id` → `evidence_id` → `scan_job_id` → `recovered_file_id` → `report_id`

## Sanitization Provenance Chain
`device_id` → `sanitization_job_id` → `verification_result_id` → `certificate_id` → `audit_root`

This provenance chain must be reflected directly in the database design.

## Audit Contract
Audit records must form a cryptographic hash chain.

**Concept:**
`AUD-001` → `AUD-002` → `AUD-003` → `AUD-004`

Each record must contain:
- event
- timestamp
- operator
- previous_hash
- current_hash

If an earlier record is modified, the verification process must detect: `TAMPER DETECTED`. This must work without blockchain.

## Offline Verification
Certificates should eventually produce an offline verification bundle containing:
- `certificate.pdf`
- `certificate.json`
- `certificate.signature`
- `public-key.pem`
- `audit-chain.json`
- `verification-instructions.txt`

The verification bundle must be independently verifiable without depending on PostgreSQL or the blockchain.
