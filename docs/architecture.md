# Architecture

## Final High-Level Architecture

```text
                    SECUREFORENS-X
                          |
                   React Web UI
                          |
                     FastAPI API
                          |
          +---------------+----------------+
          |               |                |
          v               v                v
    Windows Agent    Forensic Engine   Sanitization
          |               |                |
          |               |                |
    Device Inventory   Carving          Controlled
    Safety Engine      Recovery         Operations
    Identity Check     Fragments        Verification
                       Confidence
          |               |                |
          +---------------+----------------+
                          |
                     PostgreSQL
                          |
               +----------+----------+
               |          |          |
               v          v          v
             Audit    Certificates  Reports
               |          |          |
               +----------+----------+
                          |
                     SHA-256
                          |
                     Hash Chain
                          |
                  Digital Signature
                          |
              Optional Blockchain Anchor
```

## Important Architecture Rule
The web browser must NOT directly perform privileged physical disk operations.
The architecture must strictly remain:
`Browser → Backend → Trusted local/OS-specific execution layer → Storage/device`

Linux and macOS must remain architectural extension points, but they will not be implemented in the one-day prototype.
