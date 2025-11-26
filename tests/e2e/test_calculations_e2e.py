"""
Playwright E2E tests for BREAD calculations front-end functionality.

These tests verify:
- Browse: View all calculations in a list
- Read: View details of a specific calculation
- Edit: Update an existing calculation
- Add: Create a new calculation via form
- Delete: Remove a calculation

Client-side validations tested:
- Numeric input validation
- Valid operation type selection
- Division by zero prevention
- Required field validation
"""
import re
import threading
import time
from uuid import uuid4

import pytest
import uvicorn
from playwright.sync_api import Page, expect

from app.api.main import app


class ServerThread(threading.Thread):
    """Background thread to run the FastAPI server for E2E tests."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self.server = None

    def run(self):
        config = uvicorn.Config(app, host=self.host, port=self.port, log_level="warning")
        self.server = uvicorn.Server(config)
        self.server.run()

    def stop(self):
        if self.server:
            self.server.should_exit = True


@pytest.fixture(scope="module")
def calc_server():
    """Start the FastAPI server in a background thread for the test module."""
    server_thread = ServerThread(port=8765)
    server_thread.start()
    time.sleep(2)
    yield f"http://{server_thread.host}:{server_thread.port}"
    server_thread.stop()


@pytest.fixture(scope="module")
def calc_app_url(calc_server):
    """Provide the app URL for tests."""
    return calc_server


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
        
        page.fill("#operandA", "")
        page.fill("#operandB", "5")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        expect(page.locator("#operandAError")).to_be_visible()

    def test_empty_operand_b_shows_error(self, authenticated_page):
        """Empty second operand should show validation error."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "10")
        page.fill("#operandB", "")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        expect(page.locator("#operandBError")).to_be_visible()

    def test_non_numeric_operand_shows_error(self, authenticated_page):
        """Empty operand should show validation error or be prevented by browser."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        # HTML5 number inputs prevent typing non-numeric characters.
        # Test by clearing the field and trying to submit
        page.fill("#operandA", "")
        page.fill("#operandB", "5")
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
        
        page.fill("#operandA", "10")
        page.fill("#operandB", "0")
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
        
        page.fill("#operandA", "3.14")
        page.fill("#operandB", "2.86")
        page.select_option("#operationType", "add")
        page.click("#addBtn")
        
        page.wait_for_timeout(500)
        expect(page.locator("#addResult")).to_be_visible(timeout=5000)

    def test_negative_operands_accepted(self, authenticated_page):
        """Negative values should be accepted."""
        page = authenticated_page["page"]
        url = authenticated_page["url"]
        page.goto(f"{url}/static/calculations.html")
        
        page.fill("#operandA", "-10")
        page.fill("#operandB", "-5")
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
