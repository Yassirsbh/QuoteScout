"""QuoteScout Mock Server - Simulates an insurance comparison portal.

Usage:
    uvicorn mock_server.main:app --reload --port 8765
"""

from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from mock_server.middleware.anti_bot import AntiBotMiddleware
from mock_server.middleware.error_handlers import setup_error_handlers
from mock_server.routers import session, vehicles, locations, quotes, form
from mock_server.routers.providers import router as providers_router
from mock_server.routers.session import create_new_session

app = FastAPI(
    title="QuoteScout Mock Server",
    description="Mock insurance comparison API for portfolio demonstration",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:8765"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

app.add_middleware(AntiBotMiddleware)

setup_error_handlers(app)

app.include_router(session.router, prefix="/api/v1", tags=["session"])
app.include_router(vehicles.router, prefix="/api/v1", tags=["vehicles"])
app.include_router(locations.router, prefix="/api/v1", tags=["locations"])
app.include_router(quotes.router, prefix="/api/v1", tags=["quotes"])
app.include_router(form.router, tags=["form"])
app.include_router(providers_router, prefix="/providers", tags=["providers"])


@app.get("/", response_class=HTMLResponse)
async def root() -> HTMLResponse:
    """Landing page — auto-crea sessione e inietta CSRF nel meta tag.

    Replica il pattern reale dove i siti impostano cookie anti-bot
    e token CSRF al primo caricamento della pagina.
    """
    session_token, csrf_token = create_new_session()

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="csrf-token" content="{csrf_token}">
    <title>QuoteScout - Insurance Comparison</title>
</head>
<body>
    <h1>QuoteScout</h1>
    <p>Insurance comparison portal. <a href="/form/auto-quote">Get a quote</a></p>
    <script>window._csrfToken = "{csrf_token}";</script>
</body>
</html>"""

    response = HTMLResponse(content=html)
    response.set_cookie(
        key="_session_token",
        value=session_token,
        httponly=True,
        samesite="lax",
    )
    return response


@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}
