"""
Comprehensive TDD tests for BREAD (Browse, Read, Edit, Add, Delete) endpoints for calculations.

These tests cover:
- Authentication requirements for all endpoints
- Browse: GET /calculations - list all user's calculations
- Read: GET /calculations/{id} - get a specific calculation
- Edit: PUT /calculations/{id} - update a calculation
- Add: POST /calculations - create a new calculation
- Delete: DELETE /calculations/{id} - remove a calculation

Edge cases tested:
- Unauthorized access (no token, invalid token)
- Accessing another user's calculations (forbidden)
- Non-existent calculations (404)
- Invalid input validation
- All operation types (add, subtract, multiply, divide)
- Division by zero handling
"""

import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from app.api.main import app


client = TestClient(app)


# ============================================================================
# Helper functions
# ============================================================================

def create_test_user():
    """Create a unique test user and return credentials."""
    unique = uuid4().hex[:8]
    username = f"testuser_{unique}"
    email = f"{unique}@test.com"
    password = "testpassword123"
    
    response = client.post("/users/register", json={
        "username": username,
        "email": email,
        "password": password
    })
    assert response.status_code == 200
    
    return {"username": username, "email": email, "password": password}


def get_auth_token(email: str, password: str) -> str:
    """Get authentication token for a user."""
    response = client.post("/users/token", json={
        "email": email,
        "password": password
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def get_auth_headers(token: str) -> dict:
    """Create authorization headers from token."""
    return {"Authorization": f"Bearer {token}"}


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def authenticated_user():
    """Create a user and return auth headers."""
    user = create_test_user()
    token = get_auth_token(user["email"], user["password"])
    return {
        "user": user,
        "token": token,
        "headers": get_auth_headers(token)
    }


@pytest.fixture
def second_user():
    """Create a second user for testing cross-user access."""
    user = create_test_user()
    token = get_auth_token(user["email"], user["password"])
    return {
        "user": user,
        "token": token,
        "headers": get_auth_headers(token)
    }


# ============================================================================
# Authentication Tests (All endpoints require auth)
# ============================================================================

class TestAuthenticationRequired:
    """Test that all BREAD endpoints require authentication."""

    def test_browse_requires_auth(self):
        """GET /calculations without auth should return 401."""
        response = client.get("/calculations")
        assert response.status_code == 401
        assert "authorization required" in response.json()["detail"].lower()

    def test_read_requires_auth(self):
        """GET /calculations/{id} without auth should return 401."""
        response = client.get("/calculations/1")
        assert response.status_code == 401

    def test_add_requires_auth(self):
        """POST /calculations without auth should return 401."""
        response = client.post("/calculations", json={"a": 1, "b": 2, "type": "add"})
        assert response.status_code == 401

    def test_edit_requires_auth(self):
        """PUT /calculations/{id} without auth should return 401."""
        response = client.put("/calculations/1", json={"a": 1, "b": 2, "type": "add"})
        assert response.status_code == 401

    def test_delete_requires_auth(self):
        """DELETE /calculations/{id} without auth should return 401."""
        response = client.delete("/calculations/1")
        assert response.status_code == 401

    def test_invalid_token_rejected(self, authenticated_user):
        """Invalid token should be rejected with 401."""
        headers = {"Authorization": "Bearer invalid_token_here"}
        response = client.get("/calculations", headers=headers)
        assert response.status_code == 401

    def test_malformed_auth_header_rejected(self):
        """Malformed authorization header should be rejected."""
        headers = {"Authorization": "NotBearer sometoken"}
        response = client.get("/calculations", headers=headers)
        assert response.status_code == 401


# ============================================================================
# ADD Tests (POST /calculations)
# ============================================================================

class TestAddCalculation:
    """Test POST /calculations - creating new calculations."""

    def test_add_calculation_success(self, authenticated_user):
        """Create a simple addition calculation."""
        response = client.post(
            "/calculations",
            json={"a": 10, "b": 5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        data = response.json()
        assert data["a"] == 10
        assert data["b"] == 5
        assert data["type"] == "add"
        assert data["result"] == 15
        assert "id" in data
        assert data["user_id"] is not None

    def test_subtract_calculation(self, authenticated_user):
        """Create a subtraction calculation."""
        response = client.post(
            "/calculations",
            json={"a": 20, "b": 8, "type": "subtract"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        data = response.json()
        assert data["type"] == "subtract"
        assert data["result"] == 12

    def test_multiply_calculation(self, authenticated_user):
        """Create a multiplication calculation."""
        response = client.post(
            "/calculations",
            json={"a": 7, "b": 6, "type": "multiply"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        data = response.json()
        assert data["type"] == "multiply"
        assert data["result"] == 42

    def test_divide_calculation(self, authenticated_user):
        """Create a division calculation."""
        response = client.post(
            "/calculations",
            json={"a": 100, "b": 4, "type": "divide"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        data = response.json()
        assert data["type"] == "divide"
        assert data["result"] == 25

    def test_divide_by_zero_rejected(self, authenticated_user):
        """Division by zero should be rejected with 422."""
        response = client.post(
            "/calculations",
            json={"a": 10, "b": 0, "type": "divide"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422

    def test_invalid_operation_type_rejected(self, authenticated_user):
        """Invalid operation type should be rejected."""
        response = client.post(
            "/calculations",
            json={"a": 10, "b": 5, "type": "invalid_op"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422

    def test_case_insensitive_operation_type(self, authenticated_user):
        """Operation types should be case insensitive."""
        response = client.post(
            "/calculations",
            json={"a": 5, "b": 3, "type": "ADD"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        assert response.json()["type"] == "add"

    def test_missing_required_fields(self, authenticated_user):
        """Missing required fields should return 422."""
        # Missing 'a'
        response = client.post(
            "/calculations",
            json={"b": 5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422

        # Missing 'b'
        response = client.post(
            "/calculations",
            json={"a": 10, "type": "add"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422

        # Missing 'type'
        response = client.post(
            "/calculations",
            json={"a": 10, "b": 5},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422

    def test_float_operands(self, authenticated_user):
        """Calculations should work with float operands."""
        response = client.post(
            "/calculations",
            json={"a": 3.14, "b": 2.86, "type": "add"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        assert response.json()["result"] == pytest.approx(6.0)

    def test_negative_operands(self, authenticated_user):
        """Calculations should work with negative operands."""
        response = client.post(
            "/calculations",
            json={"a": -10, "b": -5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 201
        assert response.json()["result"] == -15


# ============================================================================
# BROWSE Tests (GET /calculations)
# ============================================================================

class TestBrowseCalculations:
    """Test GET /calculations - listing user's calculations."""

    def test_browse_empty_list(self, authenticated_user):
        """New user should have empty calculation list."""
        response = client.get("/calculations", headers=authenticated_user["headers"])
        assert response.status_code == 200
        assert response.json() == []

    def test_browse_returns_user_calculations(self, authenticated_user):
        """Browse should return all calculations for the user."""
        # Create multiple calculations
        for i in range(3):
            client.post(
                "/calculations",
                json={"a": i, "b": i + 1, "type": "add"},
                headers=authenticated_user["headers"]
            )

        response = client.get("/calculations", headers=authenticated_user["headers"])
        assert response.status_code == 200
        calculations = response.json()
        assert len(calculations) >= 3

    def test_browse_only_returns_own_calculations(self, authenticated_user, second_user):
        """User should only see their own calculations, not other users'."""
        # Create calculation for first user
        client.post(
            "/calculations",
            json={"a": 100, "b": 200, "type": "add"},
            headers=authenticated_user["headers"]
        )

        # Create calculation for second user
        client.post(
            "/calculations",
            json={"a": 999, "b": 888, "type": "multiply"},
            headers=second_user["headers"]
        )

        # First user should not see second user's calculation
        response = client.get("/calculations", headers=authenticated_user["headers"])
        calculations = response.json()
        
        for calc in calculations:
            # Should not see the 999, 888 calculation
            assert not (calc["a"] == 999 and calc["b"] == 888)

    def test_browse_returns_correct_fields(self, authenticated_user):
        """Browse should return calculations with all required fields."""
        client.post(
            "/calculations",
            json={"a": 5, "b": 3, "type": "subtract"},
            headers=authenticated_user["headers"]
        )

        response = client.get("/calculations", headers=authenticated_user["headers"])
        calculations = response.json()
        
        assert len(calculations) > 0
        calc = calculations[0]
        assert "id" in calc
        assert "a" in calc
        assert "b" in calc
        assert "type" in calc
        assert "result" in calc
        assert "user_id" in calc


# ============================================================================
# READ Tests (GET /calculations/{id})
# ============================================================================

class TestReadCalculation:
    """Test GET /calculations/{id} - reading a specific calculation."""

    def test_read_calculation_success(self, authenticated_user):
        """Read a specific calculation by ID."""
        # Create a calculation
        create_response = client.post(
            "/calculations",
            json={"a": 25, "b": 5, "type": "divide"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        # Read it back
        response = client.get(
            f"/calculations/{calc_id}",
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == calc_id
        assert data["a"] == 25
        assert data["b"] == 5
        assert data["type"] == "divide"
        assert data["result"] == 5

    def test_read_nonexistent_calculation(self, authenticated_user):
        """Reading non-existent calculation should return 404."""
        response = client.get(
            "/calculations/99999",
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_read_other_user_calculation_forbidden(self, authenticated_user, second_user):
        """User cannot read another user's calculation."""
        # Create calculation as first user
        create_response = client.post(
            "/calculations",
            json={"a": 50, "b": 25, "type": "subtract"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        # Try to read as second user - should get 404 (not revealing existence)
        response = client.get(
            f"/calculations/{calc_id}",
            headers=second_user["headers"]
        )
        assert response.status_code == 404


# ============================================================================
# EDIT Tests (PUT /calculations/{id})
# ============================================================================

class TestEditCalculation:
    """Test PUT /calculations/{id} - updating calculations."""

    def test_edit_calculation_success(self, authenticated_user):
        """Successfully update a calculation."""
        # Create a calculation
        create_response = client.post(
            "/calculations",
            json={"a": 10, "b": 5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]
        assert create_response.json()["result"] == 15

        # Update it
        response = client.put(
            f"/calculations/{calc_id}",
            json={"a": 20, "b": 10, "type": "multiply"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == calc_id
        assert data["a"] == 20
        assert data["b"] == 10
        assert data["type"] == "multiply"
        assert data["result"] == 200

    def test_edit_updates_result(self, authenticated_user):
        """Editing a calculation should recompute the result."""
        # Create a calculation
        create_response = client.post(
            "/calculations",
            json={"a": 100, "b": 4, "type": "divide"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]
        assert create_response.json()["result"] == 25

        # Change operation type
        response = client.put(
            f"/calculations/{calc_id}",
            json={"a": 100, "b": 4, "type": "subtract"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 200
        assert response.json()["result"] == 96

    def test_edit_nonexistent_calculation(self, authenticated_user):
        """Editing non-existent calculation should return 404."""
        response = client.put(
            "/calculations/99999",
            json={"a": 10, "b": 5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 404

    def test_edit_other_user_calculation_forbidden(self, authenticated_user, second_user):
        """User cannot edit another user's calculation."""
        # Create calculation as first user
        create_response = client.post(
            "/calculations",
            json={"a": 30, "b": 15, "type": "add"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        # Try to edit as second user
        response = client.put(
            f"/calculations/{calc_id}",
            json={"a": 999, "b": 999, "type": "multiply"},
            headers=second_user["headers"]
        )
        assert response.status_code == 404

    def test_edit_invalid_operation_type(self, authenticated_user):
        """Edit with invalid operation type should be rejected."""
        create_response = client.post(
            "/calculations",
            json={"a": 10, "b": 5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        response = client.put(
            f"/calculations/{calc_id}",
            json={"a": 10, "b": 5, "type": "invalid"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422

    def test_edit_division_by_zero_rejected(self, authenticated_user):
        """Edit resulting in division by zero should be rejected."""
        create_response = client.post(
            "/calculations",
            json={"a": 10, "b": 5, "type": "add"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        response = client.put(
            f"/calculations/{calc_id}",
            json={"a": 10, "b": 0, "type": "divide"},
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 422


# ============================================================================
# DELETE Tests (DELETE /calculations/{id})
# ============================================================================

class TestDeleteCalculation:
    """Test DELETE /calculations/{id} - deleting calculations."""

    def test_delete_calculation_success(self, authenticated_user):
        """Successfully delete a calculation."""
        # Create a calculation
        create_response = client.post(
            "/calculations",
            json={"a": 50, "b": 25, "type": "add"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        # Delete it
        response = client.delete(
            f"/calculations/{calc_id}",
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 204

        # Verify it's gone
        get_response = client.get(
            f"/calculations/{calc_id}",
            headers=authenticated_user["headers"]
        )
        assert get_response.status_code == 404

    def test_delete_nonexistent_calculation(self, authenticated_user):
        """Deleting non-existent calculation should return 404."""
        response = client.delete(
            "/calculations/99999",
            headers=authenticated_user["headers"]
        )
        assert response.status_code == 404

    def test_delete_other_user_calculation_forbidden(self, authenticated_user, second_user):
        """User cannot delete another user's calculation."""
        # Create calculation as first user
        create_response = client.post(
            "/calculations",
            json={"a": 75, "b": 25, "type": "subtract"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        # Try to delete as second user
        response = client.delete(
            f"/calculations/{calc_id}",
            headers=second_user["headers"]
        )
        assert response.status_code == 404

        # Verify it still exists for first user
        get_response = client.get(
            f"/calculations/{calc_id}",
            headers=authenticated_user["headers"]
        )
        assert get_response.status_code == 200

    def test_delete_removes_from_list(self, authenticated_user):
        """Deleted calculation should not appear in browse list."""
        # Create a calculation
        create_response = client.post(
            "/calculations",
            json={"a": 111, "b": 222, "type": "add"},
            headers=authenticated_user["headers"]
        )
        calc_id = create_response.json()["id"]

        # Verify it's in the list
        list_response = client.get("/calculations", headers=authenticated_user["headers"])
        assert any(c["id"] == calc_id for c in list_response.json())

        # Delete it
        client.delete(f"/calculations/{calc_id}", headers=authenticated_user["headers"])

        # Verify it's no longer in the list
        list_response = client.get("/calculations", headers=authenticated_user["headers"])
        assert not any(c["id"] == calc_id for c in list_response.json())


# ============================================================================
# Integration Tests (Full BREAD cycle)
# ============================================================================

class TestBreadIntegration:
    """Test complete BREAD workflow."""

    def test_full_bread_cycle(self, authenticated_user):
        """Test complete Browse, Read, Edit, Add, Delete cycle."""
        headers = authenticated_user["headers"]

        # ADD - Create a new calculation
        add_response = client.post(
            "/calculations",
            json={"a": 10, "b": 5, "type": "add"},
            headers=headers
        )
        assert add_response.status_code == 201
        calc_id = add_response.json()["id"]
        assert add_response.json()["result"] == 15

        # BROWSE - Should include our new calculation
        browse_response = client.get("/calculations", headers=headers)
        assert browse_response.status_code == 200
        assert any(c["id"] == calc_id for c in browse_response.json())

        # READ - Get specific calculation
        read_response = client.get(f"/calculations/{calc_id}", headers=headers)
        assert read_response.status_code == 200
        assert read_response.json()["result"] == 15

        # EDIT - Update the calculation
        edit_response = client.put(
            f"/calculations/{calc_id}",
            json={"a": 20, "b": 5, "type": "multiply"},
            headers=headers
        )
        assert edit_response.status_code == 200
        assert edit_response.json()["result"] == 100

        # Verify edit with READ
        read_response = client.get(f"/calculations/{calc_id}", headers=headers)
        assert read_response.json()["result"] == 100
        assert read_response.json()["type"] == "multiply"

        # DELETE - Remove the calculation
        delete_response = client.delete(f"/calculations/{calc_id}", headers=headers)
        assert delete_response.status_code == 204

        # Verify deletion
        read_response = client.get(f"/calculations/{calc_id}", headers=headers)
        assert read_response.status_code == 404

    def test_multiple_calculations_lifecycle(self, authenticated_user):
        """Test managing multiple calculations."""
        headers = authenticated_user["headers"]

        # Create multiple calculations with different operations
        calcs = []
        for op_type, expected in [("add", 15), ("subtract", 5), ("multiply", 50), ("divide", 2)]:
            response = client.post(
                "/calculations",
                json={"a": 10, "b": 5, "type": op_type},
                headers=headers
            )
            assert response.status_code == 201
            assert response.json()["result"] == expected
            calcs.append(response.json())

        # Browse should show all
        browse_response = client.get("/calculations", headers=headers)
        calc_ids = {c["id"] for c in browse_response.json()}
        for calc in calcs:
            assert calc["id"] in calc_ids

        # Delete half of them
        for calc in calcs[:2]:
            delete_response = client.delete(f"/calculations/{calc['id']}", headers=headers)
            assert delete_response.status_code == 204

        # Browse should show only remaining
        browse_response = client.get("/calculations", headers=headers)
        remaining_ids = {c["id"] for c in browse_response.json()}
        assert calcs[0]["id"] not in remaining_ids
        assert calcs[1]["id"] not in remaining_ids
        assert calcs[2]["id"] in remaining_ids
        assert calcs[3]["id"] in remaining_ids
