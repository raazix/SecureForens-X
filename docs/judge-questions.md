# SIH Demo Judge Attack Questions

## 1. Why not blockchain?
Blockchain requires distributed consensus across multiple untrusted nodes. In a forensic acquisition scenario, we are securing a localized chain of custody within a trusted authority's environment. Our Cryptographic Audit Chain uses the same mathematical primitives (SHA-256 hash linking) as a blockchain to ensure cryptographic immutability, but avoids the unnecessary latency, internet dependency, and complexity of a distributed ledger.

## 2. How do you know evidence was not modified?
When evidence is registered, we immediately acquire an immutable SHA-256 hash. Any future operation (e.g., scanning, reconstruction, sanitization) recalculates the target's hash and compares it against this registered hash. If a single byte changes, the operation is hard-blocked.

## 3. How does your audit chain detect tampering?
Every event in the audit chain includes a `previous_hash` and a `current_hash`. The `current_hash` is calculated over the canonical JSON representation of the event combined with the `previous_hash`. If an event is modified, deleted, or inserted, the mathematical sequence breaks, and our offline verification tool will pinpoint the exact event where the cryptographic link was severed.

## 4. What happens if two audit events have identical timestamps?
In early iterations, identical database timestamps caused the database to fall back to sorting by UUID, which broke the topological order of the hash chain. We resolved this by explicitly injecting strictly monotonic, sub-millisecond Python timestamps (`datetime.utcnow()`) combined with deterministic transaction pacing. This guarantees that events are strictly ordered both chronologically and cryptographically.

## 5. How do you prevent system-disk destruction?
Our Windows-native Safety Engine actively queries low-level OS properties (e.g., `WMI`, `DiskPart` attributes) to identify the boot disk, EFI partitions, and the primary `C:` drive. If any of these signatures match the target device, our backend hard-blocks the sanitization request. The UI is not the security boundary; the backend independently rejects the operation.

## 6. What happens if the device changes between selection and execution?
We use a Two-Snapshot Identity framework. Snapshot A is captured when the user selects the device. Snapshot B is captured immediately prior to the execution of a critical operation. The safety engine mathematically compares the serial number, model, capacity, and bus type. If any property mismatches (e.g., a drive was swapped), the operation is blocked.

## 7. Can your system work without PostgreSQL?
Yes, for evidence verification. While PostgreSQL manages the live operational workflow, we generate an **Offline Forensic Certificate**. This certificate bundles the metadata, the complete audit chain, and the manifest into a portable package. You can turn off PostgreSQL and verify the entire case mathematically on an air-gapped machine.

## 8. Can the certificate be independently verified?
Yes. The `verify_certificate.py` script requires no external dependencies. It parses the exported JSON files, re-computes the canonical hashes, and traverses the cryptographic audit chain to mathematically prove that the exported package is consistent and untampered.

## 9. What exactly does SHA-256 prove?
SHA-256 proves data integrity. It proves that the mathematical structure of the data at the time of calculation is identical to the data at the time of verification. It does not prove intent, nor does it guarantee physical destruction of hardware sectors—it only proves the state of the logical data presented to it.

## 10. Can you guarantee physical data destruction?
No software layer can guarantee 100% physical destruction on modern solid-state drives due to hardware-level wear-leveling and over-provisioning controllers that silently redirect writes. We provide a **Logical Sanitization**, which securely zeroes addressable sectors, but we explicitly classify our assurance level as "Limited" to maintain forensic credibility.

## 11. How does fragment reconstruction work?
Our engine uses fragment-aware carving. It doesn't just look for file extensions. It scans for format-specific headers (e.g., `PK\x03\x04` for ZIP/DOCX, `\xFF\xD8\xFF` for JPEG) and attempts to parse the internal structural metadata (like End of Central Directory records or JPEG End of Image markers) to reconstruct the bounded logical file.

## 12. How is confidence calculated?
Confidence is a deterministic score based on structural verification, not a probabilistic guess. For example, if a ZIP file header is found, but the End of Central Directory record is missing, the confidence score drops because the file is incomplete. If both boundaries and internal checksums match, it receives a high confidence score.

## 13. Why don't you use ML?
Machine Learning is probabilistic. In a court of law, a forensic investigator must explain exactly *why* a file was recovered or *how* a drive was sanitized. Black-box ML models destroy explainability. Our deterministic rules-based engine provides 100% reproducible and explainable provenance.

## 14. What happens if reconstruction fails?
The system gracefully categorizes the candidate as `FAILED` or `PARTIAL` and records the exact reason (e.g., "Missing EOCD marker") in the cryptographic audit trail. It does not blindly concatenate random bytes and pretend it succeeded.

## 15. What prevents path traversal?
The backend employs strict canonical path resolution using `os.path.abspath`. It verifies that the resolved absolute path of any target strictly begins with the whitelisted root directory (e.g., `demo/evidence/`). Any request attempting to traverse outside this directory via `../` or symlinks is immediately rejected by the backend.

## 16. Why use Docker?
Docker is used strictly to containerize and isolate the PostgreSQL database. This ensures rapid, reproducible deployment of our data layer without polluting the host OS.

## 17. Why is the Windows execution layer outside Docker?
Forensic operations (like querying raw disk sectors, WMI, or physical hardware properties) require direct, unfiltered access to the Windows host APIs. Putting the backend inside a Linux Docker container would require complex hypervisor passthroughs or virtualization bridges, which introduce instability and obscure true hardware identity.

## 18. What makes this different from existing forensic tools?
Existing tools either focus exclusively on recovery (like Autopsy or EnCase) or exclusively on wiping (like DBAN). SecureForens-X integrates both into a unified, cryptographically auditable workflow designed for enterprise governance, proving mathematically *who* did *what* to *which* evidence.

## 19. What is your biggest limitation?
Our primary limitation is the prototype nature of the sanitization engine. We currently perform controlled logical file deletion rather than physical drive wiping, to ensure the safety of the host machine during the SIH demonstration.

## 20. What would you build next?
We would implement a secure micro-kernel or bootable pre-execution environment (PXE/USB) to bypass the Windows OS entirely, allowing for true, direct-to-metal physical sanitization unaffected by OS-level wear-leveling abstractions.
