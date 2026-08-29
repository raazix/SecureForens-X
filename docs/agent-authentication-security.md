# Phase 26: Secure Agent Authentication & Multi-Platform Device Agent Expansion

## 1. Public-Key Challenge/Response Authentication
SecureForens-X implements a robust cryptographically secure authentication scheme for all remote agents.

### The Flow
1. **Challenge Generation**: The agent initiates an authentication request to `/api/agents/{id}/challenge`. The server generates a unique, short-lived 32-byte cryptographic nonce, securely stored in-memory or Redis.
2. **Cryptographic Signing**: The agent signs the nonce using its private key (RSA-2048 or ECDSA).
3. **Authentication Verification**: The agent submits the original nonce, the Base64-encoded signature, and its public key to `/api/agents/{id}/authenticate`. 
4. **Validation**: The server verifies the signature using the provided public key. It cross-checks the public key fingerprint against the agent's registered fingerprint. If valid, the nonce is consumed, preventing replay attacks.
5. **Session Grant**: A short-lived stateless JWT agent token is issued, carrying a distinct `sub` claim for the agent identity.

## 2. Token Boundaries
Agent tokens are inherently restricted. The `get_authenticated_agent` FastAPI dependency specifically validates the `type: agent` claim, strictly preventing agent tokens from accessing User or Case endpoints (e.g., `/api/cases` or `/api/auth/login`). Machine-to-machine communication operates in a fully isolated permission boundary.

## 3. Multi-Platform Expansion
Phase 26 expands the architecture to natively support multi-platform agent execution:
- **Windows**: `WindowsDeviceAgent` natively wraps PowerShell and PhysicalDrive access with strict read-only guarantees.
- **Linux**: `LinuxDeviceAgent` orchestrates `lsblk` and `/dev/` block device streaming natively, rejecting potentially unsafe or mutating operations.
- **macOS**: `MacOSDeviceAgent` interfaces with `diskutil` to list and acquire storage media securely.
- **Synthetic**: `SyntheticAgent` natively generates dummy streams and acts as a fully simulated device for pipeline regression testing and cryptographic simulation.

## 4. Capability Injection & Verification
Before an acquisition stream is established, Celery workers strictly verify the capability and status of the target agent:
1. `status == ONLINE`
2. `credential_status == ACTIVE`
3. Agent organization ID must strictly match the Case organization ID.
4. Agent must possess the required explicitly assigned capabilities (e.g., `RAW_IMAGE_ACCESS`).
Failure at any step immediately terminates the acquisition pipeline with deterministic errors, appending failure events to the unforgeable audit chain.
