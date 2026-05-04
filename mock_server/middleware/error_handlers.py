"""Custom error handlers for realistic HTTP responses."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


def setup_error_handlers(app: FastAPI):
    """Register custom exception handlers."""

    @app.exception_handler(403)
    async def forbidden_handler(request: Request, exc):
        return JSONResponse(
            status_code=403,
            content={
                "error": "Forbidden",
                "detail": str(exc.detail) if hasattr(exc, "detail") else "Access denied.",
                "code": "SESSION_INVALID",
            },
        )

    @app.exception_handler(428)
    async def precondition_required_handler(request: Request, exc):
        return JSONResponse(
            status_code=428,
            content={
                "error": "Precondition Required",
                "detail": str(exc.detail) if hasattr(exc, "detail") else "Anti-bot verification needed.",
                "code": "ANTIBOT_CHALLENGE",
            },
        )

    @app.exception_handler(429)
    async def rate_limit_handler(request: Request, exc):
        return JSONResponse(
            status_code=429,
            content={
                "error": "Too Many Requests",
                "detail": str(exc.detail) if hasattr(exc, "detail") else "Rate limit exceeded.",
                "code": "RATE_LIMITED",
            },
        )

    @app.exception_handler(404)
    async def not_found_handler(request: Request, exc):
        return JSONResponse(
            status_code=404,
            content={
                "error": "Not Found",
                "detail": "The requested resource does not exist.",
            },
        )
