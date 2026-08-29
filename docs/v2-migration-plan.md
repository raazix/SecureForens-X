# SecureForens-X V2 Migration Plan

## Overview
This document outlines the strategic roadmap for migrating SecureForens-X from the SIH Final Prototype (V1) to a Production-Ready Enterprise Platform (V2). The migration is phased to ensure the SIH baseline remains undisturbed while core architecture is safely abstracted.

---

### Phase 16A: Architecture Review & Baseline
- **Goal:** Freeze the SIH codebase.
- **Action:** Tag repository with `secureforens-x-sih-final`. Document current limitations (memory constraints, Windows-coupling, lack of RBAC).
- **Status:** COMPLETED.

### Phase 16B: Cross-Platform Agent Abstraction
- **Goal:** Decouple Windows-specific PowerShell logic from the backend.
- **Action:** Define a gRPC or REST interface for a `DeviceAgent`. Refactor existing `windows_agent/` into a standalone service implementing this interface.
- **Why:** Enables remote evidence acquisition and future Linux/macOS agents without changing backend APIs.

### Phase 16C: Filesystem Forensics
- **Goal:** Move beyond raw byte signatures to logical filesystem parsing.
- **Action:** Implement `FilesystemDriver` interfaces for NTFS and FAT32. Pipe unallocated cluster slack space to the existing `scanner.py`.
- **Why:** Essential for recovering fragmented files and reconstructing directory metadata (timestamps, file names).

### Phase 16D: Expanded Recovery & Fragment Graph
- **Goal:** Support more file formats and model complex fragment relationships.
- **Action:** Refactor `reconstruction.py` into a plugin architecture (`ArtifactParser`). Introduce the Fragment Graph to link non-contiguous data blocks based on logical relationships rather than pure adjacency.
- **Why:** Improves recovery rates for complex formats (PDFs, ZIPs, SQLite databases).

### Phase 16E: Enterprise Security (RBAC)
- **Goal:** Support organizational deployments.
- **Action:** Implement OAuth2/OIDC. Add `Organization`, `User`, and `Role` models. Enforce Two-Person Control for destructive or sensitive administrative operations.
- **Why:** Compliance and auditability in multi-tenant forensic labs.

### Phase 16F: Async Processing & Evidence Storage
- **Goal:** Prevent API blocking during massive evidence analysis.
- **Action:** Deploy Redis + Celery. Move `scanner.py` executions to Celery workers. Abstract evidence storage to support immutable S3 buckets.
- **Why:** Required to scale horizontally for multi-gigabyte forensic image processing.

### Phase 16G: Production Deployment Architecture
- **Goal:** Containerize the ecosystem.
- **Action:** Update Docker configurations to support Backend, Frontend, Celery Workers, and Redis natively. Ensure the hardware agent remains host-executable.
- **Why:** Reliable and scalable enterprise deployment.
