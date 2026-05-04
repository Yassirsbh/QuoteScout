"""Configurazione logging strutturato con correlation ID.

Ogni scraping session genera un UUID correlation_id che viene
incluso in ogni riga di log per tracciabilità end-to-end.
"""

import logging
import sys
from pathlib import Path


def _build_base_logger(name: str, log_file: str | None, level: int) -> logging.Logger:
    """Costruisce il logger base con handler console e file opzionale."""
    logger = logging.getLogger(name)
    logger.setLevel(level)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, mode="w", encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def get_logger(
    name: str,
    log_file: str | None = None,
    level: int = logging.INFO,
    correlation_id: str | None = None,
) -> logging.Logger | logging.LoggerAdapter:
    """Crea un logger strutturato con correlation ID opzionale.

    Con correlation_id restituisce un LoggerAdapter che prefissa ogni
    messaggio con [correlation_id].

    Args:
        name: Nome del logger
        log_file: Path al file di log (opzionale)
        level: Livello di logging
        correlation_id: UUID di correlazione per tracciare la sessione

    Returns:
        Logger o LoggerAdapter configurato
    """
    base_logger = _build_base_logger(name, log_file, level)

    if not correlation_id:
        return base_logger

    # LoggerAdapter inietta correlation_id in ogni messaggio
    class CorrelationAdapter(logging.LoggerAdapter):
        def process(self, msg, kwargs):
            return f"[{self.extra['correlation_id']}] {msg}", kwargs

    return CorrelationAdapter(base_logger, {"correlation_id": correlation_id})
