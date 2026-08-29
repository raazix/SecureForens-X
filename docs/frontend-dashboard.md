# Enterprise Dashboard & Forensic Verification (Phase 10)

This document outlines the frontend UI/UX logic and workflows implemented for the SecureForens-X dashboard, tailored for SIH judges and enterprise analysts.

## 1. Structure and Workflows
The dashboard operates as a Single-Page Application (SPA) driven by state mapping instead of deep URL routing, optimizing for a concise demonstration.

- **Dashboard Tab**: Displays macro-level metrics pulled live from the backend API (Devices, Cases, Evidence, Scans). Also features an aggregated `System Status` card indicating subsystem connectivity, and a `Recent Audit Events` timeline summarizing structural integrity milestones.
- **Case Workspace**: This is the primary forensic execution zone. A judge can select a specific Case and sequentially register Evidence, Verify SHA-256 integrity, Run Forensic Scans, and Inspect Artifact Candidates.
- **Candidate Inspection**: An interactive modal providing deep insights into *why* a candidate was flagged (Type, Offset, Confidence, Reasons). From here, the user can trigger the `Fragment-Aware Reconstruction Engine`.
- **Reconstruction Provenance**: Upon reconstruction success, the frontend visualizes the block-chain-of-custody (Evidence -> Candidate -> Logical Fragments -> Recovered File) and displays the cryptographic output hash.
- **Device Inventory**: Lists all hardware endpoints, explicitly flagging `System Disk` as `BLOCKED`.
- **Controlled Sanitization**: Enforces `DEMO ONLY` mode. Simulates target analysis, previews Pre/Post hashes, and creates an execution workspace demanding explicit execution confirmation.

## 2. Global Status Model
To ensure consistency and explainability, the dashboard uses consistent taxonomy and color logic:
- `✓ COMPLETED`, `✓ RECOVERED`, `SAFE`: Emerald Green
- `AVAILABLE`, `CONNECTED`: Emerald Green (System states)
- `CANDIDATE`, `HIGH`, `PENDING`: Blue/Indigo
- `PARTIAL`, `MEDIUM`: Amber/Yellow
- `🚨 FAILED`, `🚨 MISMATCH`, `BLOCKED`, `CRITICAL`: Rose Red

## 3. Demo Workflow Path
For SIH demonstrations, follow this sequence:
1. Load **Dashboard** (Observe system health and empty metrics).
2. Create/Select a Case in **Case Workspace**.
3. Register Evidence (e.g., `demo/evidence/sample_photo.jpg`).
4. Click `[ VERIFY INTEGRITY ]` and note the SHA-256 validation.
5. Click `[ RUN FORENSIC SCAN ]`.
6. Inspect the resulting candidates in the Data Table.
7. Click `Inspect` on a candidate and trigger `[ ATTEMPT RECONSTRUCTION ]`.
8. Observe the fragment logic, confidence reasons, and output hash.
9. Open **Device Inventory** to observe hardware safeguards (System Disk blocked).
10. Open **Sanitization (Demo)**, target `demo/target_folder`, analyze, and execute logical erasure noting the Snapshot pre/post validation.

## 4. Safety & Anti-Hallucination
The UI strictly refuses to fabricate numbers. If no endpoints exist, counts are `0`. If an operation fails, the failure state is permanently locked into view (e.g., `RECONSTRUCTION FAILED: No compatible fragment sequence established`). The application explicitly labels itself as a `CONTROLLED PROTOTYPE` to prevent implying certified hardware destruction is occurring natively on the presenter's system.
