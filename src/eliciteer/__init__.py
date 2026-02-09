"""Eliciteer — Ask a Human. Create AI-powered interviews from the command line."""

from eliciteer.client import EliciteerClient
from eliciteer.exceptions import (
    APIError,
    AuthenticationError,
    ConnectionError,
    EliciteerError,
    NotFoundError,
)

__version__ = "0.1.0"
__all__ = [
    "EliciteerClient",
    "EliciteerError",
    "APIError",
    "AuthenticationError",
    "ConnectionError",
    "NotFoundError",
    "__version__",
]
