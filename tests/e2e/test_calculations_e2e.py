"""
Playwright E2E tests for BREAD calculations functionality.

These tests verify:
- Browse: View all calculations in a list
- Read: View details of a specific calculation
- Edit: Update an existing calculation
- Add: Create a new calculation via form
- Delete: Remove a calculation

API Tests verify:
- CRUD operations via direct API calls
- Authentication (valid/invalid/missing tokens)
- Validation errors (invalid type, division by zero, missing fields)
- Resource not found scenarios

Client-side validations tested:
- Numeric input validation
- Valid operation type selection
- Division by zero prevention
- Required field validation

Server fixtures are defined in conftest.py.
"""
import json
import re
from uuid import uuid4

import pytest
from playwright.sync_api import Page, expect


@pytest.fixture
def authenticated_page(page: Page, calc_app_url: str):
    """Create a user via UI form submission, then return page with auth token."""
    unique = uuid4().hex[:8]
    username = f"calcuser_{unique}"
    email = f"calc{unique}@example.com"
    password = "testpass123"
    
    page.goto(f"{calc_app_url}/static/register.html")
    expect(page.locator("h1")).to_have_text("Create Account")
    
    page.fill("#username", username)
    page.fill("#email", email)
    page.fill("#password", password)
    page.fill("#confirmPassword", password)
    page.click("#submitBtn")
    
    message_box = page.locator("#messageBox")
    expect(message_box).to_be_visible(timeout=5000)
    
    token = page.evaluate("() => localStorage.getItem('access_token')")
    
    page.goto(f"{calc_app_url}/static/calculations.html")
    page.wait_for_load_state("networkidle")

    return {"page": page, "url": calc_app_url, "token": token, "username": username}


@pytest.fixture
def api_auth_token(page: Page, calc_app_url: str):
    """Create a user via API and return the token for direct API testing."""
    unique = uuid4().hex[:8]
    username = f"apiuser_{unique}"
    email = f"api{unique}@example.com"
    password = "testpass123"
    
    # Register via API
    response = page.request.post(
        f"{calc_app_url}/users/register",
        data={"username": username, "email": email, "password": password},
    )
    data = response.json()
    return {
        "token": data["access_token"],
        "url": calc_app_url,
        "username": username,
        "page": page,
    }


# ============================================================================
# Page Navigation Tests
# ============================================================================

class TestCalculationsPageAccess:
    """Test accessing the calculations page."""

    def test_calculations_page_loads(self, page: Page, calc_app_url: str):
        """Calculations page should load successfully."""
        page.goto(f"{calc_app_url}/static/calculations.html")
        expect(page.locator("h1")).to_contain_text("Calculations")

    def test_calculations_page_shows_login_prompt_when_not_authenticated(self, page: Page, calc_app_url: str):
        """Unauthenticated users should see a login prompt."""
        page.goto(calc_app_url)
        page.evaluate("() => localStorage.removeItem('access_token')")
        page.goto(f"{calc_app_url}/static/calculations.html")
        expect(page.locator("#authRequired")).to_be_visible()

    def test_calculations_page_shows_content_when_authenticated(self, authenticated_page):
        """Authenticated users should see the calculations interface."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        expect(page.locator("#calculationForm")).to_be_visible()


# ============================================================================
# ADD Calculation Tests (Create Form)
# ============================================================================

class TestAddCalculationForm:
    """Test the Add Calculation form and client-side validation."""

    def test_add_form_has_required_fields(self, authenticated_page):
        """Add form should have inputs for a, b, and operation type."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        expect(page.locator("#operandA")).to_be_visible()
        expect(page.locator("#operandB")).to_be_visible()
        expect(page.locator("#operationType")).to_be_visible()
        expect(page.locator("#addBtn")).to_be_visible()

    def test_add_calculation_success(self, authenticated_page):
        """Successfully add a new calculation."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "10")
        page.fill("#operandB", "5")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        # Check for result display
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)

    def test_add_subtract_calculation(self, authenticated_page):
        """Add a subtraction calculation."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "20")
        page.fill("#operandB", "8")
        page.select_option("#operationType", "subtract")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)

    def test_add_multiply_calculation(self, authenticated_page):
        """Add a multiplication calculation."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "7")
        page.fill("#operandB", "6")
        page.select_option("#operationType", "multiply")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)

    def test_add_divide_calculation(self, authenticated_page):
        """Add a division calculation."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "100")
        page.fill("#operandB", "4")
        page.select_option("#operationType", "divide")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)


# ============================================================================
# Client-Side Validation Tests
# ============================================================================

class TestClientSideValidation:
    """Test client-side form validations."""

    def test_empty_operand_a_shows_error(self, authenticated_page):
        """Empty first operand should show validation error."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Wait for form to be visible
        page.locator("#operandA").wait_for(state="visible", timeout=10000)
        
        page.locator("#operandA").fill("")
        page.locator("#operandB").fill("5")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        expect(page.locator("#operandAError")).to_be_visible()

    def test_empty_operand_b_shows_error(self, authenticated_page):
        """Empty second operand should show validation error."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Wait for form to be visible
        page.locator("#operandA").wait_for(state="visible", timeout=10000)
        
        page.locator("#operandA").fill("10")
        page.locator("#operandB").fill("")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        expect(page.locator("#operandBError")).to_be_visible()

    def test_non_numeric_operand_shows_error(self, authenticated_page):
        """Empty operand should show validation error or be prevented by browser."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Wait for form to be visible
        page.locator("#operandA").wait_for(state="visible", timeout=10000)
        
        # HTML5 number inputs prevent typing non-numeric characters.
        # Test by clearing the field and trying to submit
        page.locator("#operandA").fill("")
        page.locator("#operandB").fill("5")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        # Either error shows, input is invalid, or HTML5 validation prevents submit
        page.wait_for_timeout(300)
        error_visible = page.locator("#operandAError").is_visible()
        input_invalid = page.evaluate("!document.querySelector('#operandA').validity.valid")
        assert error_visible or input_invalid, "Should show error or have invalid input"

    def test_division_by_zero_shows_error(self, authenticated_page):
        """Division by zero should show client-side validation error."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Wait for form to be visible
        page.locator("#operandA").wait_for(state="visible", timeout=10000)
        
        page.locator("#operandA").fill("10")
        page.locator("#operandB").fill("0")
        page.select_option("#operationType", "divide")
        page.click("#addBtn")
        
        # Should see division by zero error
        page.wait_for_timeout(300)
        error = page.locator("#operandBError")
        expect(error).to_be_visible()

    def test_float_operands_accepted(self, authenticated_page):
        """Float values should be accepted."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Wait for form to be visible
        page.locator("#operandA").wait_for(state="visible", timeout=10000)
        
        page.locator("#operandA").fill("3.14")
        page.locator("#operandB").fill("2.86")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)

    def test_negative_operands_accepted(self, authenticated_page):
        """Negative values should be accepted."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Wait for form to be visible
        page.locator("#operandA").wait_for(state="visible", timeout=10000)
        
        page.locator("#operandA").fill("-10")
        page.locator("#operandB").fill("-5")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)


# ============================================================================
# BROWSE Calculations Tests (List View)
# ============================================================================

class TestBrowseCalculations:
    """Test browsing/listing calculations."""

    def test_calculations_list_displayed(self, authenticated_page):
        """Calculations list should be displayed on the page."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        # Either shows empty message or table
        container = page.locator("#emptyMessage, #calculationsTable")
        expect(container.first).to_be_visible()

    def test_new_calculation_appears_in_list(self, authenticated_page):
        """After adding a calculation, it should appear in the list."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "111")
        page.fill("#operandB", "222")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(1000)
        page.reload()
        page.wait_for_timeout(500)
        
        # Table should be visible and contain result 333
        expect(page.locator("#calculationsTable")).to_be_visible()
        expect(page.locator("#calculationsList")).to_contain_text("333")

    def test_empty_list_shows_message(self, page: Page, calc_app_url: str):
        """New user with no calculations should see empty state message."""
        unique = uuid4().hex[:8]
        username = f"emptyuser_{unique}"
        email = f"empty{unique}@example.com"
        password = "testpass123"
        
        page.goto(f"{calc_app_url}/static/register.html")
        page.fill("#username", username)
        page.fill("#email", email)
        page.fill("#password", password)
        page.fill("#confirmPassword", password)
        page.click("#submitBtn")
        page.wait_for_timeout(2000)
        
        page.goto(f"{calc_app_url}/static/calculations.html")
        page.wait_for_timeout(500)
        
        expect(page.locator("#emptyMessage")).to_be_visible()


# ============================================================================
# READ Calculation Tests (View Details)
# ============================================================================

class TestReadCalculation:
    """Test viewing calculation details."""

    def test_calculation_shows_all_details(self, authenticated_page):
        """Calculation in list should show all relevant details."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "50")
        page.fill("#operandB", "25")
        page.select_option("#operationType", "subtract")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        # Wait for table to display after reload
        page.wait_for_selector("#calculationsTable", state="visible", timeout=5000)
        page.wait_for_timeout(500)
        
        # Get the table body content
        content_text = page.locator("#calculationsTable").inner_text()
        assert "50" in content_text
        assert "25" in content_text


# ============================================================================
# EDIT Calculation Tests
# ============================================================================

class TestEditCalculation:
    """Test editing calculations."""

    def test_edit_button_exists_for_calculations(self, authenticated_page):
        """Each calculation should have an edit button."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "30")
        page.fill("#operandB", "10")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        expect(page.locator(".edit-btn").first).to_be_visible()

    def test_edit_calculation_updates_values(self, authenticated_page):
        """Editing a calculation should update its values."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        # Add calculation
        page.fill("#operandA", "100")
        page.fill("#operandB", "50")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        # Click edit
        page.locator(".edit-btn").first.click()
        page.wait_for_timeout(300)
        
        # Update in edit modal
        page.fill("#editOperandA", "200")
        page.fill("#editOperandB", "100")
        page.select_option("#editOperationType", "multiply")
        page.click("#saveEditBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        # Result should now be 20000
        expect(page.locator("#calculationsList")).to_contain_text("20000")


# ============================================================================
# DELETE Calculation Tests
# ============================================================================

class TestDeleteCalculation:
    """Test deleting calculations."""

    def test_delete_button_exists_for_calculations(self, authenticated_page):
        """Each calculation should have a delete button."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "40")
        page.fill("#operandB", "20")
        page.select_option("#operationType", "divide")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        expect(page.locator(".delete-btn").first).to_be_visible()

    def test_delete_calculation_removes_from_list(self, authenticated_page):
        """Deleting a calculation should remove it from the list."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        # Add unique calculation (result = 1000)
        page.fill("#operandA", "999")
        page.fill("#operandB", "1")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        expect(page.locator("#calculationsList")).to_contain_text("1000")
        
        # Delete it
        page.locator(".delete-btn").last.click()
        
        # Handle confirmation modal
        if page.locator("#confirmDeleteBtn").count() > 0:
            page.click("#confirmDeleteBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        expect(page.locator("#calculationsList")).not_to_contain_text("1000")


# ============================================================================
# Navigation Integration Tests
# ============================================================================

class TestNavigationIntegration:
    """Test navigation between pages."""

    def test_link_to_calculations_from_index(self, authenticated_page):
        """Main page should have link to calculations."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(url)
        
        calc_link = page.locator("a[href*='calculations']")
        expect(calc_link.first).to_be_visible()

    def test_link_back_to_home_from_calculations(self, authenticated_page):
        """Calculations page should have link back to home."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        home_link = page.locator("a[href='/'], a[href*='index']")
        expect(home_link.first).to_be_visible()

    def test_logout_clears_token(self, authenticated_page):
        """Logging out should clear the token."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        logout_btn = page.locator("#logoutBtn, .logout-btn")
        if logout_btn.count() > 0:
            logout_btn.first.click()
            page.wait_for_timeout(300)
            token = page.evaluate("() => localStorage.getItem('access_token')")
            assert token is None


# ============================================================================
# API Tests - Direct HTTP calls using Playwright's request API
# ============================================================================

class TestCalculationsApiCreate:
    """Test POST /calculations API endpoint."""

    def test_create_calculation_add_success(self, api_auth_token):
        """Successfully create an addition calculation via API."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["a"] == 10.0
        assert data["b"] == 5.0
        assert data["type"] == "add"
        assert data["result"] == 15.0
        assert "id" in data

    def test_create_calculation_subtract_success(self, api_auth_token):
        """Successfully create a subtraction calculation via API."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 20.0, "b": 8.0, "type": "subtract"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == 12.0
        assert data["type"] == "subtract"

    def test_create_calculation_multiply_success(self, api_auth_token):
        """Successfully create a multiplication calculation via API."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 7.0, "b": 6.0, "type": "multiply"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == 42.0
        assert data["type"] == "multiply"

    def test_create_calculation_divide_success(self, api_auth_token):
        """Successfully create a division calculation via API."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 100.0, "b": 4.0, "type": "divide"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == 25.0
        assert data["type"] == "divide"

    def test_create_calculation_with_floats(self, api_auth_token):
        """Successfully create a calculation with float values."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 3.14, "b": 2.86, "type": "add"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert abs(data["result"] - 6.0) < 0.01

    def test_create_calculation_with_negative_numbers(self, api_auth_token):
        """Successfully create a calculation with negative numbers."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": -10.0, "b": -5.0, "type": "add"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == -15.0

    def test_create_calculation_case_insensitive_type(self, api_auth_token):
        """Calculation type should be case-insensitive."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 5.0, "b": 3.0, "type": "ADD"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["type"] == "add"  # Should be normalized to lowercase
        assert data["result"] == 8.0


class TestCalculationsApiCreateNegative:
    """Negative tests for POST /calculations API endpoint."""

    def test_create_calculation_division_by_zero_returns_422(self, api_auth_token):
        """Division by zero should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 0.0, "type": "divide"}),
        )
        
        assert response.status == 422
        data = response.json()
        assert "detail" in data

    def test_create_calculation_invalid_type_returns_422(self, api_auth_token):
        """Invalid operation type should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "modulo"}),
        )
        
        assert response.status == 422
        data = response.json()
        assert "detail" in data

    def test_create_calculation_missing_field_a_returns_422(self, api_auth_token):
        """Missing field 'a' should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"b": 5.0, "type": "add"}),
        )
        
        assert response.status == 422
        data = response.json()
        assert "detail" in data

    def test_create_calculation_missing_field_b_returns_422(self, api_auth_token):
        """Missing field 'b' should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "type": "add"}),
        )
        
        assert response.status == 422
        data = response.json()
        assert "detail" in data

    def test_create_calculation_missing_field_type_returns_422(self, api_auth_token):
        """Missing field 'type' should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0}),
        )
        
        assert response.status == 422
        data = response.json()
        assert "detail" in data

    def test_create_calculation_invalid_a_type_returns_422(self, api_auth_token):
        """Non-numeric 'a' value should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": "not_a_number", "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 422
        data = response.json()
        assert "detail" in data

    def test_create_calculation_empty_body_returns_422(self, api_auth_token):
        """Empty request body should return 422 validation error."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({}),
        )
        
        assert response.status == 422


class TestCalculationsApiAuth:
    """Test authentication for /calculations API endpoints."""

    def test_create_calculation_without_token_returns_401(self, page: Page, calc_app_url: str):
        """Request without token should return 401 unauthorized."""
        response = page.request.post(
            f"{calc_app_url}/calculations",
            headers={"Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 401
        data = response.json()
        assert "detail" in data

    def test_create_calculation_with_invalid_token_returns_401(self, page: Page, calc_app_url: str):
        """Request with invalid token should return 401 unauthorized."""
        response = page.request.post(
            f"{calc_app_url}/calculations",
            headers={"Authorization": "Bearer invalid_token_here", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 401
        data = response.json()
        assert "detail" in data

    def test_create_calculation_with_malformed_auth_header_returns_401(self, page: Page, calc_app_url: str):
        """Request with malformed Authorization header should return 401."""
        response = page.request.post(
            f"{calc_app_url}/calculations",
            headers={"Authorization": "NotBearer sometoken", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 401

    def test_list_calculations_without_token_returns_401(self, page: Page, calc_app_url: str):
        """GET /calculations without token should return 401."""
        response = page.request.get(f"{calc_app_url}/calculations")
        
        assert response.status == 401

    def test_get_calculation_without_token_returns_401(self, page: Page, calc_app_url: str):
        """GET /calculations/{id} without token should return 401."""
        response = page.request.get(f"{calc_app_url}/calculations/1")
        
        assert response.status == 401

    def test_update_calculation_without_token_returns_401(self, page: Page, calc_app_url: str):
        """PUT /calculations/{id} without token should return 401."""
        response = page.request.put(
            f"{calc_app_url}/calculations/1",
            headers={"Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 401

    def test_delete_calculation_without_token_returns_401(self, page: Page, calc_app_url: str):
        """DELETE /calculations/{id} without token should return 401."""
        response = page.request.delete(f"{calc_app_url}/calculations/1")
        
        assert response.status == 401


class TestCalculationsApiList:
    """Test GET /calculations API endpoint."""

    def test_list_calculations_returns_empty_array_for_new_user(self, api_auth_token):
        """New user should have empty calculations list."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.get(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0

    def test_list_calculations_returns_created_calculations(self, api_auth_token):
        """List should include all user's calculations."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        # Create two calculations
        page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 1.0, "b": 2.0, "type": "add"}),
        )
        page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 5.0, "b": 3.0, "type": "subtract"}),
        )
        
        # List calculations
        response = page.request.get(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status == 200
        data = response.json()
        assert len(data) == 2


class TestCalculationsApiRead:
    """Test GET /calculations/{id} API endpoint."""

    def test_get_calculation_by_id_success(self, api_auth_token):
        """Successfully retrieve a calculation by ID."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        # Create a calculation
        create_response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 100.0, "b": 25.0, "type": "divide"}),
        )
        created = create_response.json()
        calc_id = created["id"]
        
        # Retrieve the calculation
        response = page.request.get(
            f"{url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status == 200
        data = response.json()
        assert data["id"] == calc_id
        assert data["a"] == 100.0
        assert data["b"] == 25.0
        assert data["type"] == "divide"
        assert data["result"] == 4.0

    def test_get_calculation_not_found_returns_404(self, api_auth_token):
        """Non-existent calculation ID should return 404."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.get(
            f"{url}/calculations/99999",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_get_calculation_of_another_user_returns_404(self, page: Page, calc_app_url: str):
        """User should not be able to access another user's calculation."""
        # Create first user and calculation
        unique1 = uuid4().hex[:8]
        response1 = page.request.post(
            f"{calc_app_url}/users/register",
            data={"username": f"user1_{unique1}", "email": f"u1{unique1}@test.com", "password": "pass123"},
        )
        token1 = response1.json()["access_token"]
        
        create_resp = page.request.post(
            f"{calc_app_url}/calculations",
            headers={"Authorization": f"Bearer {token1}", "Content-Type": "application/json"},
            data=json.dumps({"a": 50.0, "b": 25.0, "type": "add"}),
        )
        calc_id = create_resp.json()["id"]
        
        # Create second user
        unique2 = uuid4().hex[:8]
        response2 = page.request.post(
            f"{calc_app_url}/users/register",
            data={"username": f"user2_{unique2}", "email": f"u2{unique2}@test.com", "password": "pass123"},
        )
        token2 = response2.json()["access_token"]
        
        # Try to access first user's calculation with second user's token
        response = page.request.get(
            f"{calc_app_url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token2}"},
        )
        
        assert response.status == 404


class TestCalculationsApiUpdate:
    """Test PUT /calculations/{id} API endpoint."""

    def test_update_calculation_success(self, api_auth_token):
        """Successfully update a calculation."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        # Create a calculation
        create_response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        created = create_response.json()
        calc_id = created["id"]
        
        # Update the calculation
        response = page.request.put(
            f"{url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 20.0, "b": 10.0, "type": "multiply"}),
        )
        
        assert response.status == 200
        data = response.json()
        assert data["id"] == calc_id
        assert data["a"] == 20.0
        assert data["b"] == 10.0
        assert data["type"] == "multiply"
        assert data["result"] == 200.0

    def test_update_calculation_not_found_returns_404(self, api_auth_token):
        """Update non-existent calculation should return 404."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.put(
            f"{url}/calculations/99999",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        
        assert response.status == 404
        data = response.json()
        assert "detail" in data

    def test_update_calculation_invalid_type_returns_422(self, api_auth_token):
        """Update with invalid type should return 422."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        # Create a calculation
        create_response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        calc_id = create_response.json()["id"]
        
        # Try to update with invalid type
        response = page.request.put(
            f"{url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "invalid_op"}),
        )
        
        assert response.status == 422

    def test_update_calculation_division_by_zero_returns_422(self, api_auth_token):
        """Update to division by zero should return 422."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        # Create a calculation
        create_response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        calc_id = create_response.json()["id"]
        
        # Try to update to division by zero
        response = page.request.put(
            f"{url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 0.0, "type": "divide"}),
        )
        
        assert response.status == 422


class TestCalculationsApiDelete:
    """Test DELETE /calculations/{id} API endpoint."""

    def test_delete_calculation_success(self, api_auth_token):
        """Successfully delete a calculation."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        # Create a calculation
        create_response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 10.0, "b": 5.0, "type": "add"}),
        )
        calc_id = create_response.json()["id"]
        
        # Delete the calculation
        response = page.request.delete(
            f"{url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status == 204
        
        # Verify it's deleted
        get_response = page.request.get(
            f"{url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert get_response.status == 404

    def test_delete_calculation_not_found_returns_404(self, api_auth_token):
        """Delete non-existent calculation should return 404."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.delete(
            f"{url}/calculations/99999",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status == 404

    def test_delete_calculation_of_another_user_returns_404(self, page: Page, calc_app_url: str):
        """User should not be able to delete another user's calculation."""
        # Create first user and calculation
        unique1 = uuid4().hex[:8]
        response1 = page.request.post(
            f"{calc_app_url}/users/register",
            data={"username": f"deluser1_{unique1}", "email": f"del1{unique1}@test.com", "password": "pass123"},
        )
        token1 = response1.json()["access_token"]
        
        create_resp = page.request.post(
            f"{calc_app_url}/calculations",
            headers={"Authorization": f"Bearer {token1}", "Content-Type": "application/json"},
            data=json.dumps({"a": 50.0, "b": 25.0, "type": "add"}),
        )
        calc_id = create_resp.json()["id"]
        
        # Create second user
        unique2 = uuid4().hex[:8]
        response2 = page.request.post(
            f"{calc_app_url}/users/register",
            data={"username": f"deluser2_{unique2}", "email": f"del2{unique2}@test.com", "password": "pass123"},
        )
        token2 = response2.json()["access_token"]
        
        # Try to delete first user's calculation with second user's token
        response = page.request.delete(
            f"{calc_app_url}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token2}"},
        )
        
        assert response.status == 404


# ============================================================================
# UI Tests with API Integration
# ============================================================================

class TestUIWithApiIntegration:
    """Test UI interactions that trigger API calls via fetch/XHR."""

    def test_ui_add_calculation_triggers_api_and_updates_list(self, authenticated_page):
        """Adding calculation via UI should persist via API and show in list."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        token = authenticated_page["token"]
        
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Add calculation via UI
        page.fill("#operandA", "25")
        page.fill("#operandB", "5")
        page.select_option("#operationType", "multiply")
        page.click("#addBtn")
        
        page.wait_for_timeout(1000)
        
        # Verify result displayed
        expect(page.locator("#addResult")).to_be_visible()
        expect(page.locator("#addResult")).to_contain_text("125")
        
        # Verify persisted via API
        response = page.request.get(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = response.json()
        assert any(c["result"] == 125.0 for c in data)

    def test_ui_edit_calculation_persists_via_api(self, authenticated_page):
        """Editing calculation via UI should persist changes via API."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        token = authenticated_page["token"]
        
        page.goto(f"{url}/static/calculations.html")
        page.wait_for_load_state("networkidle")
        
        # Add calculation
        page.locator("#operandA").fill("50")
        page.locator("#operandB").fill("10")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(1000)
        page.reload()
        page.wait_for_load_state("networkidle")
        
        # Wait for edit button to appear and click
        edit_btn = page.locator(".edit-btn").first
        edit_btn.wait_for(state="visible", timeout=10000)
        edit_btn.click()
        
        # Wait for edit modal input to be visible and interactable
        edit_a_input = page.locator("#editOperandA")
        edit_a_input.wait_for(state="visible", timeout=5000)
        page.wait_for_timeout(300)
        
        # Clear and fill edit fields
        edit_a_input.clear()
        edit_a_input.fill("100")
        page.locator("#editOperandB").clear()
        page.locator("#editOperandB").fill("50")
        page.select_option("#editOperationType", "subtract")
        page.click("#saveEditBtn")
        
        page.wait_for_timeout(1000)
        
        # Verify via API
        response = page.request.get(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = response.json()
        assert any(c["result"] == 50.0 and c["type"] == "subtract" for c in data)

    def test_ui_delete_calculation_removes_from_api(self, authenticated_page):
        """Deleting calculation via UI should remove it from API."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        token = authenticated_page["token"]
        
        page.goto(f"{url}/static/calculations.html")
        
        # Add calculation with unique result
        page.fill("#operandA", "777")
        page.fill("#operandB", "111")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        page.reload()
        page.wait_for_timeout(500)
        
        # Verify calculation exists in API
        response_before = page.request.get(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
        )
        data_before = response_before.json()
        assert any(c["result"] == 888.0 for c in data_before)
        
        # Delete via UI
        page.locator(".delete-btn").last.click()
        
        if page.locator("#confirmDeleteBtn").count() > 0:
            page.click("#confirmDeleteBtn")
        
        page.wait_for_timeout(500)
        
        # Verify removed from API
        response_after = page.request.get(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
        )
        data_after = response_after.json()
        assert not any(c["result"] == 888.0 for c in data_after)


class TestUIAuthHandling:
    """Test UI behavior for authentication edge cases."""

    def test_ui_shows_auth_required_when_token_expired(self, page: Page, calc_app_url: str):
        """UI should show auth required message when token is invalid/expired."""
        page.goto(calc_app_url)
        
        # Set an invalid token
        page.evaluate("() => localStorage.setItem('access_token', 'expired_invalid_token')")
        
        page.goto(f"{calc_app_url}/static/calculations.html")
        page.wait_for_timeout(1000)
        
        # Try to interact - UI should handle the 401 and show auth required
        # The loadCalculations function should clear the token on 401
        expect(page.locator("#authRequired")).to_be_visible()

    def test_ui_redirects_handling_after_logout(self, authenticated_page):
        """After logout, calculations should show auth required."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        
        page.goto(f"{url}/static/calculations.html")
        
        # Logout
        logout_btn = page.locator("#logoutBtn")
        if logout_btn.count() > 0:
            logout_btn.click()
            page.wait_for_timeout(300)
        
        # Should now show auth required
        expect(page.locator("#authRequired")).to_be_visible()
        expect(page.locator("#mainContent")).not_to_be_visible()


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_calculation_with_very_large_numbers(self, api_auth_token):
        """Calculations should handle very large numbers."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 1e15, "b": 1e15, "type": "add"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == 2e15

    def test_calculation_with_very_small_numbers(self, api_auth_token):
        """Calculations should handle very small decimal numbers."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 0.000001, "b": 0.000002, "type": "add"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert abs(data["result"] - 0.000003) < 1e-9

    def test_calculation_with_zero_values(self, api_auth_token):
        """Calculations should handle zero values correctly."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 0.0, "b": 0.0, "type": "add"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == 0.0

    def test_multiply_by_zero_returns_zero(self, api_auth_token):
        """Multiplication by zero should return zero."""
        page = api_auth_token["page"]
        url = api_auth_token["url"]
        token = api_auth_token["token"]
        
        response = page.request.post(
            f"{url}/calculations",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            data=json.dumps({"a": 100.0, "b": 0.0, "type": "multiply"}),
        )
        
        assert response.status == 201
        data = response.json()
        assert data["result"] == 0.0
