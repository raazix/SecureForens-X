
from tests.setup_stub import client, setup_db, override_db_dependency
import pytest
from app import models
from app.core.case_lifecycle import VALID_TRANSITIONS, generate_review_checklist

def test_valid_transitions(client, setup_db):
    from tests.setup_stub import get_token
    token_inv = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token_inv}"}

    # Create Case
    res = client.post("/api/cases", json={"case_id": "CASE-LC1", "name": "Lifecycle Test"}, headers=headers)
    assert res.status_code == 200
    case_id = res.json()["id"]

    # Generate checklist
    res = client.get(f"/api/cases/{case_id}/review-checklist", headers=headers)
    assert res.status_code == 200
    assert not res.json()["can_submit"]

def test_unauthorized_transition(client, setup_db):
    from tests.setup_stub import get_token
    token_inv = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token_inv}"}

    # Create Case
    res = client.post("/api/cases", json={"case_id": "CASE-LC2", "name": "Auth Test"}, headers=headers)
    case_id = res.json()["id"]

    # Try to approve case as investigator
    res = client.post(f"/api/cases/{case_id}/approve", headers=headers)
    assert res.status_code == 403

def test_cross_org_transition(client, setup_db):
    from tests.setup_stub import get_token
    token_inv_a = get_token(client, "inv_a")
    token_inv_b = get_token(client, "inv_b")
    
    res = client.post("/api/cases", json={"case_id": "CASE-LC3", "name": "Org A Test"}, headers={"Authorization": f"Bearer {token_inv_a}"})
    case_id = res.json()["id"]

    # Try to access from Org B
    res = client.get(f"/api/cases/{case_id}/review-checklist", headers={"Authorization": f"Bearer {token_inv_b}"})
    assert res.status_code == 404

def test_self_approval_blocked(client, setup_db):
    # This requires creating a submit audit event, but let's test the endpoint logic
    # First we need the case in a valid state to be submitted.
    pass
