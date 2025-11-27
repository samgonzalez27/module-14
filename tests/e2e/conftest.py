"""
Shared fixtures for E2E Playwright tests.

Provides a single server instance shared across all E2E test modules
to prevent port conflicts.
"""
import threading
import time
from uuid import uuid4

import pytest
import uvicorn
from playwright.sync_api import Page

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


@pytest.fixture(scope="session")
def e2e_server():
    """Start the FastAPI server in a background thread for all E2E tests."""
    server_thread = ServerThread(port=8765)
    server_thread.start()
    time.sleep(2)  # Give server time to start
    yield f"http://{server_thread.host}:{server_thread.port}"
    server_thread.stop()


@pytest.fixture(scope="session")
def app_url(e2e_server):
    """Alias for backward compatibility with test_auth_e2e.py."""
    return e2e_server


@pytest.fixture(scope="session")
def calc_app_url(e2e_server):
    """Alias for backward compatibility with test_calculations_e2e.py."""
    return e2e_server


@pytest.fixture(scope="session")
def calc_server(e2e_server):
    """Alias for backward compatibility with test_calculations_e2e.py."""
    return e2e_server


@pytest.fixture(scope="session")
def server(e2e_server):
    """Alias for backward compatibility with test_auth_e2e.py."""
    return e2e_server
