# Scope

## One-Day Implementation Constraint
This is a one-day SIH prototype. The scope is strictly defined to ensure a working, credible demo.

### DO BUILD
- Windows-first implementation
- React dashboard
- FastAPI backend
- PostgreSQL metadata storage
- Docker for PostgreSQL
- Windows device inventory
- Safety engine
- Controlled sanitization workflow
- Controlled file/folder erasure
- Forensic scanner
- Limited file carving & limited fragmented recovery
- Explainable confidence scoring
- SHA-256 & hash-chained audit
- Certificate generation & offline verification
- Professional dashboard

### DO NOT BUILD TODAY
- Kubernetes
- Microservices
- Custom kernel drivers
- Complete enterprise IAM
- Full cloud deployment
- Every filesystem & file format
- Complex ML pipeline
- Full blockchain infrastructure & distributed network
- Production-grade multi-OS agents
- Dangerous unrestricted disk-wiping functionality

## Execution Modes
The platform must support four execution modes:

1. **DEMO_MODE**: Controlled virtual/raw test target.
2. **ANALYSIS_MODE**: Read-only forensic image/evidence analysis.
3. **INVENTORY_MODE**: Real device detection and capability inspection. No destructive writes.
4. **HARDWARE_SANITIZATION_MODE**: Disabled by default. Requires explicit controlled authorization.

### SIH Demo Usage
- **Real USB**: Use primarily for inventory, identification, safety analysis, and capability inspection.
- **Controlled Test Target**: Use for sanitization demonstration.
- **Forensic Image**: Use for forensic recovery demonstration.
*Never use the Windows system disk as a demo sanitization target.*

## Job State Machines

### Sanitization
`CREATED` → `SAFETY_CHECKING` → `AWAITING_CONFIRMATION` → `IDENTITY_RECHECKING` → `EXECUTING` → `VERIFYING` → `AUDITING` → `CERTIFICATE_GENERATING` → `COMPLETED`
**(Failure States: BLOCKED, FAILED, CANCELLED, DEVICE_DISCONNECTED, IDENTITY_MISMATCH, VERIFICATION_FAILED)**

### Forensics
`CREATED` → `HASHING_SOURCE` → `SCANNING` → `VALIDATING` → `RECONSTRUCTING` → `CLASSIFYING` → `HASHING_OUTPUTS` → `REPORTING` → `COMPLETED`
