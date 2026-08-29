# Phase 19: Forensic Fragment Graph & Advanced Reconstruction

## Overview
The deterministic Fragment Graph architecture replaces the linear reconstruction engine. Instead of iterating linearly through fragments and merging sequentially, SecureForens-X now treats all potential fragments (NTFS Extents or Signature-carved blobs) as nodes in a graph. Potential relationships between fragments are evaluated and scored as edges. The engine then employs deterministic algorithms to find the highest-scoring valid reconstruction path.

## Core Components
### 1. FragmentNode
Represents a contiguous block of data. Nodes are generated from:
- **NTFS Extents**: Identified from MFT parsing (`$DATA` runlists).
- **Signature Carving**: Blobs identified by magic bytes (JPEG/PNG/PDF signatures) when filesystem metadata is missing.

### 2. FragmentEdge
Represents a directed relationship between two nodes, along with a Compatibility Score and a reason. A directed edge from A to B means "Fragment B logically follows Fragment A".

### 3. CompatibilityEngine
Contains the logic for scoring edges and enforcing security boundaries.

## Edge Scoring Rules (CompatibilityEngine)
Edges are scored deterministically based on structural and logical relationships:

1. **NTFS Continuity (+1000)**: If two nodes are derived from the same `$DATA` attribute runlist and their logical offsets are perfectly contiguous, they are assigned a maximum compatibility score.
2. **Signature/Header Proximity (+50)**: If a node is identified via signature carving and exists physically near another node without conflict, it receives a minor score bump, although NTFS continuity always supersedes pure physical proximity.
3. **Conflicts (0 or Invalid)**: Overlapping logical offsets within the same file stream result in a direct conflict. Such edges are not created.

## Determinism Guarantees
SecureForens-X strictly enforces determinism to preserve cryptographic auditability and reproducibility:
- **No Randomness**: `UUID` or `timestamp` generation is forbidden during graph execution and relationship mapping.
- **Deterministic Node IDs**: Nodes are uniquely identified by a combination of their physical and logical offsets, not random strings.
- **Sorted Iteration**: Nodes and edges are strictly sorted by physical offset before graph traversal. If two edges have identical scores, the engine breaks ties based on predefined, static rules (e.g., shortest physical distance).
- **Audit Logging**: Graph creation, compatibility evaluation, and path selection are logged to the cryptographic Audit V2 chain using deterministic `sequence_numbers`.

## Ambiguity Limits & Resolution
If the pathfinding algorithm identifies two or more distinct paths with the exact same total length and the exact same compatibility score, the engine will **NOT** guess.
- The reconstruction status is immediately set to `AMBIGUOUS`.
- The engine halts reconstruction for that candidate.
- An `AMBIGUOUS MANUAL REVIEW REQUIRED` alert is surfaced in the UI.
- The analyst must manually review the nodes and edges, preserving the forensic principle of not inventing evidence or injecting artificial certainty.

## Security Boundaries
- The engine enforces a hard limit of `MAX_CANDIDATE_PATHS` (default: 100) and `MAX_FRAGMENTS_PER_CANDIDATE` (default: 100) to prevent algorithmic complexity attacks (e.g., deeply nested or cyclic graphs).
- All graph operations remain READ-ONLY against the evidence disk. The target evidence is only read to extract chunks for the final reconstruction validation and output, avoiding any disk corruption or write-back.
