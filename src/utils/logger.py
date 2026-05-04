"""Logger JSON strutturato per scraping distribuito.

Emette JSON single-line su stdout — compatibile con CloudWatch Logs, Datadog, ELK.

Output format:
    {"correlationId": "abc123", "country": "de", "callerId": "de_allianz",
     "severity": "INFO", "message": "Session started"}
"""

import json
import traceback


class Logger:
    """Logger JSON strutturato con correlation ID, country e severity.

    Garantisce tracciabilità end-to-end in ambienti distribuiti (Lambda, ECS).

    Usage:
        logger = Logger(correlation_id="abc123", country="de", caller_id="de_allianz")
        logger.info("Session started")
        logger.error("Request failed", status_code=403)
    """

    def __init__(self, correlation_id: str, country: str, caller_id: str):
        self._ctx = {
            "correlationId": correlation_id,
            "country": country,
            "callerId": caller_id,
        }

    def _emit(self, level: str, message: str, **kwargs) -> None:
        payload = {**self._ctx, "severity": level, "message": message}
        if kwargs:
            payload.update(kwargs)
        if level in ("ERROR", "CRITICAL"):
            tb = traceback.format_exc()
            if tb.strip() != "NoneType: None":
                payload["stackTrace"] = tb
        print(json.dumps(payload), flush=True)

    def debug(self, message: str, **kwargs) -> None:
        self._emit("DEBUG", message, **kwargs)

    def info(self, message: str, **kwargs) -> None:
        self._emit("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs) -> None:
        self._emit("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs) -> None:
        self._emit("ERROR", message, **kwargs)

    def critical(self, message: str, **kwargs) -> None:
        self._emit("CRITICAL", message, **kwargs)
