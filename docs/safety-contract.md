# Safety Contract

Safety is a first-class requirement. 

## Protected Targets
The system must detect and protect:
- Windows system disk & Boot disk
- Current system volume
- EFI & Recovery partitions
- Pagefile & Hibernation-related system storage
- Mounted critical volumes
- System-protected storage
- Read-only/offline states

## Device Identity Verification
Never rely only on a drive letter or PhysicalDrive number. Before any destructive execution, the system must re-identify the selected device.

**Two-Snapshot Concept:**
- **SNAPSHOT A**: Selection-time identity
- **SNAPSHOT B**: Pre-execution identity

**Comparison criteria:**
- Serial number
- Model
- Capacity
- Bus type
- Physical disk identity

If the identity changes between snapshots, the operation is **BLOCKED**.

## Operation vs. Assurance
Do NOT equate "operation completed" with "secure erasure guaranteed". 
The system must distinguish between:
- **Operation Status** (e.g., COMPLETED)
- **Assurance Status** (e.g., LIMITED)

Example:
- Operation Status: COMPLETED
- Verification: READ-BACK PASSED
- Assurance: LIMITED (especially for SSD/NVMe/flash media)

Never make unsupported claims about guaranteed physical erasure.
