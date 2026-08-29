
from tests.setup_stub import client, setup_db, override_db_dependency
import pytest
from app import models
from app.core.compliance import generate_case_compliance_report, generate_organization_compliance_report

@pytest.fixture(scope="module")
def setup_db_compliance(setup_db):
    """Ensure compliance tests don't pollute other tests"""
    db = setup_db
    
    org = models.Organization(id="ORG-COMPLIANCE-TEST", name="Compliance Org")
    db.add(org)
    db.commit()
    
    case1 = models.ForensicCase(
        id="CASE-COMP-001",
        case_id="TEST-CASE-COMP-001",
        organization_id=org.id,
        name="Compliance Test Case",
        status="ACTIVE"
    )
    db.add(case1)
    
    ev1 = models.Evidence(
        id="EV-COMP-001",
        case_id=case1.id,
        source_path="/dev/null",
        status="SEALED"
    )
    db.add(ev1)
    db.commit()
    
    yield db

def test_generate_case_compliance(setup_db_compliance):
    db = setup_db_compliance
    case_id = "CASE-COMP-001"
    
    report = generate_case_compliance_report(db, case_id)
    
    assert report.case_id == "TEST-CASE-COMP-001"
    assert report.organization_id == "ORG-COMPLIANCE-TEST"
    assert report.compliance_score <= 100
    assert "report_hash" in report.model_dump()
    assert report.generated_from == "secureforens-x"
    
    controls = {c.control_id: c for c in report.controls}
    assert "EVIDENCE_SEALING" in controls
    assert controls["EVIDENCE_SEALING"].status == "PASS"

def test_generate_org_compliance(setup_db_compliance):
    db = setup_db_compliance
    org_id = "ORG-COMPLIANCE-TEST"
    
    report = generate_organization_compliance_report(db, org_id)
    
    assert report.organization_id == org_id
    assert report.total_cases == 1
    assert report.evidence_totals == 1
    assert report.sealed_evidence == 1
    assert report.unsealed_evidence == 0
    assert report.compliance_score <= 100
    assert "report_hash" in report.model_dump()

def test_determinism_compliance(setup_db_compliance):
    db = setup_db_compliance
    case_id = "CASE-COMP-001"
    
    run1 = generate_case_compliance_report(db, case_id)
    run2 = generate_case_compliance_report(db, case_id)
    run3 = generate_case_compliance_report(db, case_id)
    
    assert run1.report_hash == run2.report_hash == run3.report_hash
    assert run1.compliance_score == run2.compliance_score == run3.compliance_score

def test_unsealed_evidence_failure(setup_db_compliance):
    db = setup_db_compliance
    case2 = models.ForensicCase(
        id="CASE-COMP-002",
        case_id="TEST-CASE-COMP-002",
        organization_id="ORG-COMPLIANCE-TEST",
        name="Compliance Test Case 2",
        status="ACTIVE"
    )
    db.add(case2)
    ev2 = models.Evidence(
        id="EV-COMP-002",
        case_id=case2.id,
        source_path="/dev/null",
        status="PROCESSING"
    )
    db.add(ev2)
    db.commit()
    
    report = generate_case_compliance_report(db, "CASE-COMP-002")
    controls = {c.control_id: c for c in report.controls}
    assert controls["EVIDENCE_SEALING"].status == "FAIL"
    assert controls["EVIDENCE_SEALING"].severity == "CRITICAL"
    
def test_no_mutation(setup_db_compliance):
    db = setup_db_compliance
    initial_count = db.query(models.Evidence).count()
    
    generate_case_compliance_report(db, "CASE-COMP-001")
    generate_organization_compliance_report(db, "ORG-COMPLIANCE-TEST")
    
    post_count = db.query(models.Evidence).count()
    assert initial_count == post_count
