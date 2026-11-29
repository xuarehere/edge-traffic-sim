"""Authentication utilities for EdgeTrafficSim Portal Skeleton."""

from __future__ import annotations

import hmac
from typing import Optional

from skeleton.config import PortalConfig


def verify_credentials(username: str, password: str, cfg: PortalConfig) -> bool:
    """Verify admin credentials using constant-time comparison."""
    user_ok = hmac.compare_digest(username.strip(), cfg.admin_username)
    pass_ok = hmac.compare_digest(password.strip(), cfg.admin_password)
    return user_ok and pass_ok


def extract_bearer_or_cookie_token(
    cookie_token: Optional[str],
    authorization_header: Optional[str],
) -> Optional[str]:
    """Extract session token from HTTP cookie or Authorization Bearer header."""
    if cookie_token:
        return cookie_token
    if authorization_header:
        if authorization_header.startswith("Bearer "):
            return authorization_header[7:].strip()
        return authorization_header.strip()
    return None


def is_token_valid(token: Optional[str], cfg: PortalConfig) -> bool:
    """Check whether a presented session token matches the active portal token."""
    if not token:
        return False
    return hmac.compare_digest(token, cfg.auth_secret_token)
