from __future__ import annotations

from typing import Any, Dict, List, Optional


class VehicleImageryError(Exception):
    """Base class of every error this package raises."""


class APIConnectionError(VehicleImageryError):
    """No answer arrived: network problem or timeout."""


class APIError(VehicleImageryError):
    """The API answered with an error status."""

    def __init__(self, message: str, status: int, body: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body


class AuthenticationError(APIError):
    """401: the API key is missing or invalid."""


class PermissionDeniedError(APIError):
    """403: the plan of this key does not include the request."""


class RateLimitError(APIError):
    """429: too many requests."""


class NotFoundError(APIError):
    """404: one part of the path does not exist.

    ``not_found`` names that part, for example ``"model"``.
    ``alternatives`` lists what exists at that place instead.
    """

    @property
    def not_found(self) -> Optional[str]:
        return self.body.get("not_found") if isinstance(self.body, dict) else None

    @property
    def alternatives(self) -> List[str]:
        groups: Dict[str, List[Any]] = {}
        if isinstance(self.body, dict):
            groups = self.body.get("alternatives") or {}
        return [str(name) for names in groups.values() for name in names]


_BY_STATUS = {
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    429: RateLimitError,
}


def error_from_response(status: int, body: Any) -> APIError:
    message = body.get("error") if isinstance(body, dict) else None
    if not isinstance(message, str):
        message = f"The API answered with status {status}"
    return _BY_STATUS.get(status, APIError)(message, status, body)
