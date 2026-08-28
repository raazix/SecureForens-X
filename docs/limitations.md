# Limitations

As a one-day SIH prototype, the platform has strict intentional limitations to ensure successful delivery.

## Operating System Limitations
- Windows-first implementation only.
- Linux and macOS are architectural extension points but will NOT be implemented in this phase.
- No custom kernel drivers are built.

## Storage and Execution Limitations
- No dangerous unrestricted disk-wiping functionality. Hardware sanitization is disabled by default and used only in controlled targets.
- Database (PostgreSQL) is used strictly for metadata, not for storing evidence or full disk images.

## Feature Exclusions
- No Kubernetes or Microservices architecture.
- No complete enterprise IAM.
- No full cloud deployment.
- No complex ML pipelines (fake AI is strictly avoided).
- Blockchain is optional and not part of the core infrastructure.
- Filesystem-aware recovery is limited; the focus is on raw signature-carved artifacts for P0 file types (JPEG, PNG, PDF, ZIP, DOCX, XLSX).
