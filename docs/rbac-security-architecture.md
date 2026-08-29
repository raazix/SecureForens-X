# Phase 22: Enterprise Identity & RBAC Security Architecture

SecureForens-X implements a robust, multi-tenant Enterprise Identity and Role-Based Access Control (RBAC) architecture designed to strictly enforce organization-level isolation and role-based permissions.

## Core Security Principles

1. **Strict Organization Isolation**: A user must NEVER be able to access another organization's cases, evidence, scans, recovered files, certificates, or sensitive operations merely by knowing their UUID. Unauthorized access to cross-organization resources must return `404 Not Found` to prevent resource enumeration.
2. **Deterministic Cryptographic Audit**: All security-relevant actions (authentication, authorization denials, sensitive operations) must be deterministically logged into the Cryptographic Audit V2 chain without breaking the `sequence_number` determinism.
3. **Two-Person Integrity (TPI)**: Sensitive operations (e.g., Data Deletion, Hardware Sanitization) require explicit approval from a separate authorized user (Requester != Approver) in an `ADMIN` role.
4. **Offline Certificate Verification**: Offline verification must remain purely cryptographic and self-contained, not requiring a database connection, authentication, or network access.

## Identity & Access Models

The system introduces three primary entities to manage identity:

- **Organization**: Represents an enterprise tenant. All `ForensicCase` entities are hard-bound to an Organization.
- **User**: Represents an authenticated identity.
- **OrganizationMembership**: The bridging entity that binds a User to an Organization and assigns them a specific `role` within that scope.

### Roles and Permissions

- **ADMIN**: Can manage the organization, create users, request/approve sensitive operations.
- **INVESTIGATOR**: Can create cases, register evidence, start acquisitions, and execute scans.
- **REVIEWER**: Can view cases, verify evidence, and view scan results. Cannot modify or execute operations.
- **AUDITOR**: Can only view the cryptographic audit logs and certificates.

## Access Enforcement Pipeline

Access control is enforced at the FastAPI routing layer using Dependency Injection (`Depends()`).

### 1. Authentication (`get_current_user`)
Validates the JWT token presented in the `Authorization: Bearer` header. Returns the `User` object.

### 2. Role Enforcement (`require_role`)
A dependency factory that checks if the authenticated user has at least one `OrganizationMembership` matching the required roles for the endpoint.

### 3. Organization Isolation (`verify_case_access`)
Before returning or operating on a resource, the system resolves the resource's `case_id`, determines the `organization_id` of the case, and validates that the `User` has an active membership in that specific organization.

```python
def verify_case_access(case_id: str, user: models.User, db: Session):
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    memberships = get_user_memberships(user, db)
    org_ids = [m.organization_id for m in memberships]
    
    if case.organization_id not in org_ids:
        # We log the violation, but return 404 to prevent enumeration
        from audit.chain import append_event
        append_event(db, "AUTHORIZATION", "CASE_ACCESS_DENIED", {"case_id": case.id, "user_id": user.id})
        raise HTTPException(status_code=404, detail="Case not found")
```

## Cascading Security on Resources

Because all forensic resources are hierarchically bound to a `ForensicCase`, the security model cascades downwards:

1. **ForensicCase** ➔ Bound to `Organization`
2. **Evidence** ➔ Bound to `ForensicCase`
3. **AcquisitionJob** ➔ Bound to `Evidence`
4. **ScanJob** ➔ Bound to `Evidence`
5. **ArtifactCandidate** ➔ Bound to `ScanJob`
6. **RecoveredFile** ➔ Bound to `ArtifactCandidate`
7. **Certificate** ➔ Bound to `ForensicCase`

For any endpoint accessing a lower-level resource (e.g., `/api/recovery/results/{id}`), the system resolves the tree up to the `ForensicCase` to perform the `verify_case_access` check.

## Sensitive Operations Workflow (Two-Person Rule)

Certain actions are deemed too critical for a single user to execute unilaterally.

1. **Request**: A user (`INVESTIGATOR` or `ADMIN`) initiates a `SensitiveOperationRequest`. State becomes `PENDING`.
2. **Approval**: A DIFFERENT user with the `ADMIN` role must approve the request.
3. **Enforcement**: If `approver_id == requester_id`, the system forcibly rejects the approval and logs a `ROLE_PERMISSION_DENIED` audit event.
4. **Execution**: Once state becomes `APPROVED`, the engine orchestrates the underlying action (e.g., triggering a Celery task for secure sanitization).

## Integration with Cryptographic Audit V2

All access denials and sensitive operations are securely logged. Because PostgreSQL `LOCK TABLE IN EXCLUSIVE MODE` and `nextval()` are used during `append_event`, the sequence is guaranteed to be deterministic even under heavy concurrent RBAC checks.
