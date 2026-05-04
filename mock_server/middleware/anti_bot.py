"""Anti-bot middleware simulating real-world protection mechanisms."""

import time
import random
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class AntiBotMiddleware(BaseHTTPMiddleware):
    """Middleware that validates session cookies and CSRF tokens."""

    def __init__(self, app):
        super().__init__(app)
        self._requests = {}

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ["/", "/health"]:
            return await call_next(request)

        if request.url.path == "/api/v1/session/start":
            return await call_next(request)

        # I provider usano autenticazione propria (JWT, API key) — nessun cookie di sessione
        if request.url.path.startswith("/providers/"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        self._requests[client_ip] = [t for t in self._requests.get(client_ip, []) if now - t < 60]
        self._requests[client_ip].append(now)

        if len(self._requests[client_ip]) > 200:
            return JSONResponse({"detail": "Rate limit exceeded. Please slow down."}, status_code=429)

        session_cookie = request.cookies.get("_session_token")

        # Il trigger casuale si applica solo a richieste senza sessione valida
        # (richieste autenticate saltano il check anti-bot casuale)
        if not session_cookie and random.random() < 0.05:
            return JSONResponse(
                {"detail": "Precondition Required: Anti-bot verification needed."},
                status_code=428,
            )

        if not session_cookie:
            if not request.url.path.startswith("/api/v1/vehicles"):
                return JSONResponse({"detail": "Forbidden: Valid session required."}, status_code=403)

        if request.method in ("POST", "PUT", "DELETE"):
            csrf_header = request.headers.get("X-XSRF-TOKEN")
            if not csrf_header:
                return JSONResponse({"detail": "Forbidden: CSRF token missing."}, status_code=403)

        response = await call_next(request)
        return response
