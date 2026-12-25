"""Car images by brand, model, year, factory paint color and view.

Client for the Vehicle Imagery API: https://vehicleimagery.com/documentation
"""

from ._client import VehicleImagery
from ._errors import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    VehicleImageryError,
)
from ._version import __version__

__all__ = [
    "APIConnectionError",
    "APIError",
    "AuthenticationError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitError",
    "VehicleImagery",
    "VehicleImageryError",
    "__version__",
]
