"""OS credential vault wrapper for API keys using keyring."""

import keyring
from keyring.errors import PasswordDeleteError

SECRET_SERVICE = "eikairon_secrets"


def set_secret(name: str, value: str) -> None:
    """Store a secret value securely in the OS credential vault."""
    cleaned = value.strip()
    if name.strip() and cleaned:
        keyring.set_password(SECRET_SERVICE, name.strip(), cleaned)


def get_secret(name: str) -> str:
    """Retrieve a secret value from the OS credential vault."""
    if not name.strip():
        return ""
    return keyring.get_password(SECRET_SERVICE, name.strip()) or ""


def delete_secret(name: str) -> None:
    """Delete a secret from the OS credential vault if it exists."""
    if not name.strip():
        return
    try:
        keyring.delete_password(SECRET_SERVICE, name.strip())
    except PasswordDeleteError:
        pass


def has_secret(name: str) -> bool:
    """Return True if a secret exists in the OS credential vault."""
    return bool(get_secret(name))
