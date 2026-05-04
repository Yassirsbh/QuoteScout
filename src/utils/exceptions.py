"""Gerarchia di eccezioni per gli scraper.

ScraperException trasporta payload, headers e response per facilitare
il debugging in produzione (logged in CloudWatch / Sentry).

MissingPremiumException è una Exception standalone (non ScraperException):
viene lanciata internamente quando il premio non viene trovato, poi
catturata e ri-lanciata come ScraperException dal caller con il contesto
completo (payload, headers, response).
"""


class ScraperException(Exception):
    """Eccezione base per tutti gli errori di scraping — è retryable via Tenacity."""

    def __init__(
        self,
        message: str,
        exception_type: str,
        payload=None,
        headers=None,
        response=None,
    ):
        self.message = message
        self.exception_type = exception_type
        self.payload = payload
        self.headers = headers
        self.response = response

    def __str__(self) -> str:
        return self.message


class MissingPremiumException(Exception):
    """Lanciata quando il premio non è presente nella risposta.

    Non estende ScraperException: viene catturata internamente e
    ri-lanciata come ScraperException con il payload completo.
    """
    pass


class NotSupportedException(ScraperException):
    """Lanciata quando website o country non è implementato."""

    def __init__(self, message: str):
        super().__init__(message, exception_type="NOT_SUPPORTED")


class SessionExpiredException(ScraperException):
    """Cookie di sessione o token non più validi."""

    def __init__(self, message: str = "Session expired"):
        super().__init__(message, exception_type="SESSION_EXPIRED")


class RateLimitException(ScraperException):
    """Rate limit raggiunto (HTTP 429)."""

    def __init__(self, message: str = "Rate limit exceeded", response=None):
        super().__init__(message, exception_type="RATE_LIMITED", response=response)


class AntiBotException(ScraperException):
    """Protezione anti-bot attivata (HTTP 403/428)."""

    def __init__(self, message: str = "Anti-bot challenge triggered", response=None):
        super().__init__(message, exception_type="ANTIBOT_BLOCKED", response=response)
