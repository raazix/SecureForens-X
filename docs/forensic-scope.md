# Forensic Scope

## Priority Formats (P0)
The one-day prototype should prioritize the following file formats:
- JPEG
- PNG
- PDF
- ZIP
- DOCX
- XLSX

The system may describe these as "raw signature-carved artifacts" unless filesystem-aware recovery is actually implemented.

## Fragment Reconstruction
Fragment reconstruction should be limited to a controlled demonstrable case (preferably a fragmented JPEG).
The system must preserve multiple candidate reconstructions rather than silently replacing one result with another.

## Confidence Scoring
Recovery confidence must be explainable. It must NOT simply claim "AI says 94%".
Instead, use measurable forensic signals:
- Signature validity (e.g., 20%)
- Structure validation (e.g., 25%)
- Metadata consistency (e.g., 15%)
- Fragment continuity (e.g., 20%)
- Integrity checks (e.g., 20%)

The final score must be reproducible, explainable, and clearly presented (e.g., 94/100 HIGH CONFIDENCE).
