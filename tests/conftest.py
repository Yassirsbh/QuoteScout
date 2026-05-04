"""Pytest configuration — avvia il mock server in background per i test di integrazione.

test_mock_server.py usa TestClient (no rete reale).
test_api_flow.py chiama get_premium() che si connette a localhost:8765,
quindi ha bisogno del server realmente in ascolto.
"""

import sys
import time
import threading
from pathlib import Path

import pytest
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mock_server.main import app


@pytest.fixture(scope="session", autouse=True)
def mock_server_process():
    """Avvia il mock server su localhost:8765 per tutta la sessione di test."""
    config = uvicorn.Config(app, host="127.0.0.1", port=8765, log_level="error")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Attendi che il server sia pronto
    time.sleep(1.5)

    yield

    server.should_exit = True
