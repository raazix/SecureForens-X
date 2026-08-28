# Data Storage Contract

## PostgreSQL Usage
PostgreSQL is strictly for structured metadata. It should store:
- devices
- cases
- evidence metadata
- scan jobs
- recovered-file metadata
- sanitization jobs
- verification results
- audit logs
- certificates
- hashes
- relationships & statuses
- confidence scores

## Storage Limitations
- **Do NOT store** entire forensic disk images in PostgreSQL.
- Actual evidence, disk images, recovered files, and generated reports should remain in controlled filesystem/object storage.
- Every evidence artifact must have an integrity hash.

## Digital Twin Concept
The platform should provide a Digital Storage/Evidence Twin represented as a structure:
`DEVICE → PARTITION → FILESYSTEM → FILES → ARTIFACTS → OPERATIONS → VERIFICATION → AUDIT`

- Do NOT introduce a graph database. PostgreSQL relationships are sufficient for the prototype.
- The frontend will visualize the relationships as a graph.

## Initial Database Entities
Plan for the following tables initially:
- devices
- forensic_cases
- evidence
- scan_jobs
- recovered_files
- sanitization_jobs
- verification_results
- audit_logs
- certificates

*Do not create unnecessary tables yet.*
