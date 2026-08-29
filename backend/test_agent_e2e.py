import requests
import json
import time

BASE_URL = "http://localhost:8000"

def get_auth_token():
    print("Logging in as admin...")
    resp = requests.post(f"{BASE_URL}/api/auth/login", data={
        "username": "admin",
        "password": "password123"
    })
    resp.raise_for_status()
    return resp.json()["access_token"]

def main():
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    print("Registering synthetic agent...")
    resp = requests.post(f"{BASE_URL}/api/agents/register", headers=headers, json={
        "agent_name": "E2E Synthetic Agent",
        "agent_version": "1.0",
        "platform": "synthetic",
        "capabilities": {"READ_ONLY_DEVICE_ACCESS": True, "HASH_STREAMING": True},
        "status": "ONLINE"
    })
    resp.raise_for_status()
    agent = resp.json()
    agent_id = agent["id"]
    print(f"Registered Agent: {agent_id}")
    
    print("Listing devices on agent...")
    resp = requests.get(f"{BASE_URL}/api/agents/{agent_id}/devices", headers=headers)
    resp.raise_for_status()
    devices = resp.json()
    print(f"Found {len(devices)} devices: {[d['device_id'] for d in devices]}")
    
    synth_dev = devices[0]["device_id"]
    
    # Check if case exists
    resp = requests.get(f"{BASE_URL}/api/cases", headers=headers)
    cases = resp.json()
    if not cases:
        print("Creating Case...")
        resp = requests.post(f"{BASE_URL}/api/cases", headers=headers, json={
            "case_id": "AGENT-CASE-001",
            "name": "Agent E2E Test"
        })
        case = resp.json()
    else:
        case = cases[0]
        
    print(f"Using Case: {case['id']}")
    
    print("Registering Evidence...")
    resp = requests.post(f"{BASE_URL}/api/evidence", headers=headers, json={
        "case_id": case["id"],
        "source_path": synth_dev
    })
    if not resp.ok:
        print(f"Evidence Registration Failed: {resp.text}")
    resp.raise_for_status()
    evidence = resp.json()
    ev_id = evidence["id"]
    print(f"Registered Evidence: {ev_id}")
    
    print("Starting Acquisition...")
    resp = requests.post(f"{BASE_URL}/api/acquisition/start", headers=headers, json={
        "evidence_id": ev_id,
        "agent_id": agent_id,
        "device_id": synth_dev
    })
    resp.raise_for_status()
    job = resp.json()
    job_id = job["id"]
    print(f"Acquisition Job: {job_id}")
    
    # Poll
    while True:
        resp = requests.get(f"{BASE_URL}/api/acquisition/{job_id}", headers=headers)
        status = resp.json()["status"]
        print(f"Status: {status}")
        if status in ["COMPLETED", "FAILED"]:
            break
        time.sleep(1)

    assert status == "COMPLETED", "Acquisition failed"
    print("Acquisition via Agent Completed Successfully!")

if __name__ == "__main__":
    main()
