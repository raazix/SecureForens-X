import pytest
from app.core.operational_readiness import check_operational_readiness

def test_operational_readiness():
    # Will attempt to connect to DB, Redis, etc.
    report = check_operational_readiness()
    
    assert report.overall_status in ["READY", "DEGRADED", "NOT_READY"]
    
    checks = {c.name: c.status for c in report.checks}
    assert "DATABASE" in checks
    assert "REDIS" in checks
    assert "CELERY" in checks
    assert "STORAGE" in checks
    assert "MIGRATIONS" in checks
    assert "AUDIT_CHAIN" in checks
    assert "CUSTODY_CHAIN" in checks
    
def test_no_secrets_in_readiness():
    report = check_operational_readiness()
    
    for check in report.checks:
        assert "password" not in check.message.lower()
        assert "redis://" not in check.message.lower()
        assert "postgresql://" not in check.message.lower()
