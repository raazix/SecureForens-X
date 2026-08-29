# SIH FINAL DEMO SCRIPT

**Target Duration:** 6-7 Minutes
**Theme:** Detect ➔ Protect ➔ Verify ➔ Recover ➔ Explain ➔ Audit ➔ Prove

---

## 00:00 — Problem & Introduction
* **Speaker:** "Solid state drives and modern storage are notoriously difficult to forensically sanitize or recover. When a judge asks for proof that a drive was wiped, or that evidence was recovered without tampering, traditional tools offer fragmented logs. SecureForens-X is a unified, cryptographically auditable platform that proves mathematically *who* did *what* to *which* evidence."

## 00:30 — Dashboard & System Status
* **Action:** Open Enterprise Dashboard.
* **Speaker:** "This is our command center. It provides real-time oversight of our Device Inventory, Active Cases, and Audit Status. Notice that we detect the host system disks immediately."

## 01:00 — Evidence Registration & Safety
* **Action:** Navigate to Evidence -> Register New Evidence. Select the C: drive target (e.g., C:\Windows).
* **Speaker:** "Safety is our absolute priority. If I attempt to acquire or wipe the host's system drive, our backend Windows Agent independently blocks it. It evaluates the physical hardware identity, not just a UI path."

## 01:30 — SHA-256 Integrity Verification
* **Action:** Select the `synthetic_forensic_sample.bin`. Click Register. Click Verify Integrity.
* **Speaker:** "We will use a controlled synthetic sample for this demonstration. Upon registration, we calculate an immutable SHA-256 hash. This hash locks the evidence state. Any future operation mathematically verifies this hash. If a single bit changes, the operation is hard-blocked."

## 02:00 — Forensic Scan
* **Action:** Navigate to Analysis -> Start Scan. Select the evidence.
* **Speaker:** "We now execute a read-only forensic signature scan. The engine identifies format-specific headers within the binary blob."

## 02:30 — Reconstruction
* **Action:** Navigate to Candidates. Select a candidate and click Attempt Recovery.
* **Speaker:** "Our reconstruction engine doesn't just guess based on probabilities. It performs fragment-aware structural analysis to carve the exact logical boundaries of the file."

## 03:30 — Confidence & Provenance
* **Action:** Show the recovered file details.
* **Speaker:** "Notice the Confidence Score. This is a deterministic calculation based on verifiable structural markers like 'End of Central Directory' records, providing 100% explainable provenance to a judge, without relying on black-box Machine Learning."

## 04:00 — Cryptographic Audit Chain
* **Action:** Open the Audit Chain view.
* **Speaker:** "Every single action we just took was recorded in a Hash-Linked Cryptographic Audit Chain. Each event hashes its own canonical payload combined with the previous event's hash, creating an immutable timeline."

## 04:30 — Certificate Generation
* **Action:** Navigate to Certificates. Click Certify Export.
* **Speaker:** "We package this complete mathematical proof into an Offline Forensic Certificate."

## 05:00 — Offline Verification & Tamper Detection
* **Action:** Stop the backend and database. Run `python verify_certificate.py demo/certificates/CERT-<id>`.
* **Speaker:** "The system is now completely offline. I am running our standalone verifier against the exported package. It mathematically validates the entire chain of custody."
* **Action:** Run the tamper script (`python scripts/demo_tamper.py <dir> audit`), then run verifier again.
* **Speaker:** "If a malicious actor changes a single byte in the audit log, the cryptographic link breaks. The verifier instantly detects the tampering."

## 05:30 — Controlled Sanitization
* **Action:** Restart backend. Navigate to Sanitization. Select a controlled target.
* **Speaker:** "For the sanitization phase, we enforce a strict Two-Snapshot Identity Framework. If the device hardware identity changes between selection and execution, the system halts."

## 06:00 — Execution & Assurance
* **Action:** Execute logical wipe on the synthetic target.
* **Speaker:** "The operation completes, but notice we explicitly label the physical assurance as 'Limited'. We do not make false claims about SSD physical sector destruction. We prioritize technical credibility and forensic truth."

## 06:30 — Final Value Proposition
* **Speaker:** "SecureForens-X delivers a technically rigorous, cryptographically defensible, and perfectly reproducible forensic workflow. Detect, Protect, Verify, Recover, Explain, Audit, and Prove. Thank you."
