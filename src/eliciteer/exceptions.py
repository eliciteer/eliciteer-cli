"""Custom exceptions for the Eliciteer CLI."""


class EliciteerError(Exception):
    """Base exception for all Eliciteer errors."""


class NotFoundError(EliciteerError):
    """Raised when a resource is not found (HTTP 404)."""


class APIError(EliciteerError):
    """Raised when the API returns an unexpected error."""


class ConnectionError(EliciteerError):
    """Raised when the API is unreachable."""


class AuthenticationError(EliciteerError):
    """Raised when authentication fails (HTTP 401/403)."""
