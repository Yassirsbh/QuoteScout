"""Session management router."""

import time
import uuid
from fastapi import APIRouter, Response

router = APIRouter()

SESSIONS: dict[str, dict] = {}


def create_new_session() -> tuple[str, str]:
    """Create a new session entry and return (session_token, csrf_token)."""
    session_token = str(uuid.uuid4())
    csrf_token = str(uuid.uuid4())
    SESSIONS[session_token] = {
        "csrf_token": csrf_token,
        "created_at": time.time(),
    }
    return session_token, csrf_token


@router.post("/session/start")
async def start_session(response: Response):
    """Initialize a new scraping session with CSRF token."""
    session_token, csrf_token = create_new_session()

    response.set_cookie(
        key="_session_token",
        value=session_token,
        httponly=True,
        samesite="lax",
    )

    return {
        "status": "OK",
        "session_token": session_token,
        "csrf_token": csrf_token,
        "message": "Session started. Include CSRF token in X-XSRF-TOKEN header for POST requests.",
    }
