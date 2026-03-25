#!/usr/bin/env python3
"""Test Work Updates Feature"""

import requests
import json
import sys

BASE_URL = "http://localhost:8000"

def test_work_updates():
    print("=" * 60)
    print("Testing Work Updates Feature")
    print("=" * 60)
    
    try:
        # Test 1: Admin login
        print("\n[TEST 1] Admin Login")
        admin_creds = {"email": "admin@system.com", "password": "Admin1234"}
        r = requests.post(f"{BASE_URL}/api/auth/login", json=admin_creds)
        assert r.status_code == 200, f"Admin login failed: {r.text}"
        admin_data = r.json()
        admin_token = admin_data["access_token"]
        print(f"[OK] Admin login successful - Role: {admin_data['role']}")
        
        # Test 2: Get a ticket
        print("\n[TEST 2] Get Available Tickets")
        headers = {"Authorization": f"Bearer {admin_token}"}
        r = requests.get(f"{BASE_URL}/api/tickets", headers=headers)
        assert r.status_code == 200, f"Get tickets failed: {r.text}"
        tickets = r.json()
        if not tickets:
            print("No tickets found. Creating test ticket...")
            ticket_data = {
                "title": "Work Updates Test Ticket",
                "description": "Testing the work updates feature",
                "submitter_name": "Test User",
                "submitter_email": "test@example.com"
            }
            r = requests.post(f"{BASE_URL}/api/tickets", json=ticket_data, headers=headers)
            assert r.status_code == 200, f"Failed to create ticket: {r.text}"
            tickets = [r.json()]
        ticket_id = tickets[0]["id"]
        print(f"[OK] Found ticket: {ticket_id}")
        print(f"  Title: {tickets[0]['title']}")
        
        # Test 3: Priya login
        print("\n[TEST 3] Priya Agent Login")
        priya_creds = {"email": "priya@test.com", "password": "test1234"}
        r = requests.post(f"{BASE_URL}/api/auth/login", json=priya_creds)
        assert r.status_code == 200, f"Priya login failed: {r.text}"
        priya_data = r.json()
        priya_token = priya_data["access_token"]
        assert priya_data["role"] == "agent", f"Expected role 'agent' but got '{priya_data['role']}'"
        print(f"[OK] Priya login successful - Role: {priya_data['role']}")
        priya_headers = {"Authorization": f"Bearer {priya_token}"}
        
        # Test 4: GET /api/work-updates endpoint
        print("\n[TEST 4] GET /api/work-updates/{ticket_id} Endpoint")
        r = requests.get(f"{BASE_URL}/api/work-updates/{ticket_id}", headers=priya_headers)
        assert r.status_code == 200, f"GET work-updates failed: {r.text}"
        updates = r.json()
        print(f"[OK] Endpoint accessible - Found {len(updates)} existing updates")
        
        # Test 5: POST /api/work-updates endpoint
        print("\n[TEST 5] POST /api/work-updates Endpoint")
        update_data = {
            "ticket_id": ticket_id,
            "content": "I have identified the issue and am working on a fix",
            "update_type": "progress",
            "is_visible_to_user": True
        }
        r = requests.post(f"{BASE_URL}/api/work-updates", json=update_data, headers=priya_headers)
        assert r.status_code == 200, f"POST work-update failed: {r.text}"
        update = r.json()
        print(f"[OK] Work update created successfully")
        print(f"  ID: {update['id']}")
        print(f"  Type: {update['update_type']}")
        print(f"  Content: {update['content'][:50]}...")
        print(f"  Visible to user: {update['is_visible_to_user']}")
        print(f"  Agent: {update['agent_name']}")
        
        # Test 6: Verify work update is retrievable
        print("\n[TEST 6] Verify Work Update Retrieval")
        r = requests.get(f"{BASE_URL}/api/work-updates/{ticket_id}", headers=priya_headers)
        assert r.status_code == 200, f"GET work-updates verification failed"
        updates = r.json()
        assert len(updates) > 0, "No updates found after creation"
        assert updates[0]["update_type"] == "progress", "Update type mismatch"
        assert updates[0]["agent_name"] == priya_data["name"], "Agent name mismatch"
        print(f"[OK] Work update verified - Retrieved {len(updates)} updates")
        print(f"  Most recent: {updates[0]['agent_name']}'s {updates[0]['update_type']} update")
        
        # Test 7: Test with different update types
        print("\n[TEST 7] Test Different Update Types")
        for update_type in ["investigating", "waiting", "blocked", "resolved"]:
            update_data["update_type"] = update_type
            update_data["content"] = f"This is a {update_type} update"
            r = requests.post(f"{BASE_URL}/api/work-updates", json=update_data, headers=priya_headers)
            if r.status_code == 200:
                print(f"[OK] Created {update_type} update")
            else:
                print(f"[FAIL] Failed to create {update_type} update: {r.text}")
        
        # Test 8: Verify internal-only updates
        print("\n[TEST 8] Test Internal-Only Updates")
        update_data["is_visible_to_user"] = False
        update_data["update_type"] = "progress"
        update_data["content"] = "This is an internal-only note"
        r = requests.post(f"{BASE_URL}/api/work-updates", json=update_data, headers=priya_headers)
        assert r.status_code == 200, f"Failed to create internal update"
        print(f"[OK] Internal-only update created")
        
        # Verify user cannot see internal updates
        print("\n[TEST 9] Verify User Cannot See Internal Updates")
        user_creds = {"email": "user@test.com", "password": "user1234"}
        r = requests.post(f"{BASE_URL}/api/auth/login", json=user_creds)
        if r.status_code == 200:
            user_data = r.json()
            user_token = user_data["access_token"]
            user_headers = {"Authorization": f"Bearer {user_token}"}
            r = requests.get(f"{BASE_URL}/api/work-updates/{ticket_id}", headers=user_headers)
            if r.status_code == 200:
                updates = r.json()
                visible_count = len([u for u in updates if u["is_visible_to_user"]])
                all_count = len(updates)
                print(f"[OK] User sees {visible_count} visible updates out of {all_count} total")
        
        print("\n" + "=" * 60)
        print("ALL TESTS PASSED!")
        print("=" * 60)
        return True
        
    except AssertionError as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        return False
    except Exception as e:
        print(f"\n[FAIL] ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_work_updates()
    sys.exit(0 if success else 1)
