"""Proxy configuration utilities.

Provides a clean interface for configuring HTTP/HTTPS proxies.
In a real-world scenario, this would integrate with services like
BrightData, Oxylabs, or custom proxy pools.
"""

import os


def get_proxy_config() -> dict | None:
    """Return proxy configuration from environment or placeholder.

    Returns:
        Dict with 'http' and 'https' keys, or None if not configured.
    """
    proxy_url = os.getenv("PROXY_URL")
    if not proxy_url:
        return None
    return {
        "http": proxy_url,
        "https": proxy_url,
    }


def format_proxy_url(host: str, port: int, username: str, password: str) -> str:
    """Format a proxy URL with authentication.

    Args:
        host: Proxy host
        port: Proxy port
        username: Auth username
        password: Auth password

    Returns:
        Formatted proxy URL
    """
    return f"http://{username}:{password}@{host}:{port}"
