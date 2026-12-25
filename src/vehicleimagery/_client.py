from __future__ import annotations

import json
import os
import random
import time
from typing import Any, Dict, List, Mapping, Optional, Union
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from ._errors import APIConnectionError, error_from_response
from ._version import __version__

Part = Union[str, int]


class VehicleImagery:
    """Client for the Vehicle Imagery API.

    >>> vi = VehicleImagery()  # reads the key from VI_API_KEY
    >>> vi.model_image("Volkswagen", "Golf")["image_url"]

    A client holds no open connections and can be shared between threads.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = "https://api.vehicleimagery.com",
        timeout: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        key = api_key or os.environ.get("VI_API_KEY")
        if not key:
            raise ValueError("Pass an API key or set the environment variable VI_API_KEY.")
        self._api_key = key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries

    def __repr__(self) -> str:
        return f"VehicleImagery(base_url={self.base_url!r})"

    # Catalog

    def brands(self) -> List[str]:
        """All brands."""
        return self._list("brands", "brands")

    def models(self, brand: str) -> List[str]:
        """The models of a brand."""
        return self._list("models", brand)

    def years(self, brand: str, model: str) -> List[int]:
        """The years of a model: the first year of every generation and facelift."""
        return self._list("years", brand, model)

    def variants(self, brand: str, model: str, year: Part) -> List[str]:
        """The body variants of a year, for example ``["Hatchback", "Estate"]``."""
        return self._list("variants", brand, model, year)

    def trims(self, brand: str, model: str, year: Part, variant: str) -> List[str]:
        """The trims of a variant."""
        return self._list("trims", brand, model, year, variant)

    def views(self, brand: str, model: str, year: Part, variant: str, trim: str) -> List[str]:
        """The camera views that exist for a car."""
        found = self._get(brand, model, year, variant, trim).get("views") or {}
        return [view for view, exists in found.items() if exists]

    def colors(self, brand: str, model: str, year: Part, variant: str, trim: str) -> List[str]:
        """The names of the paint colors of a car."""
        return self._list("colors", brand, model, year, variant, trim, "colors")

    def features(self, brand: str, model: str, year: Part, variant: str, trim: str) -> Dict[str, Any]:
        """Which options (shadow, transparency, mirroring) work for a car."""
        return self._get(brand, model, year, variant, trim, "features").get("features") or {}

    def car(self, brand: str, model: str, year: Part, variant: str, trim: str) -> Dict[str, Any]:
        """Views, features and colors of a car in one call."""
        return self._get(brand, model, year, variant, trim, "all")

    def search(self, query: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Brands and models that match a text, best match first."""
        return self._get("search", q=query, limit=limit).get("results") or []

    # Images

    def model_image(self, brand: str, model: str, **options: Any) -> Dict[str, Any]:
        """One image of a model, without naming a year, variant or trim.

        Takes the newest year. Narrow it down with ``year``, ``variant`` and ``view``.
        All image options work here too, see :meth:`image`.
        """
        return self._get(brand, model, "image", **options)

    def image(
        self,
        brand: str,
        model: str,
        year: Part,
        variant: str,
        trim: str,
        view: str = "front_left",
        **options: Any,
    ) -> Dict[str, Any]:
        """One image of a car. The link is in ``image_url`` and can go straight into an ``<img>``.

        Options are passed on as they are, for example ``color="Arctic White"``,
        ``width=1200``, ``format="webp"``, ``ratio="16:9"``, ``shadow=True`` or
        ``transparency=True``. The documentation lists all of them:
        https://vehicleimagery.com/documentation
        """
        return self._get(brand, model, year, variant, trim, view, **options)

    def image_by_id(self, car_id: Part, view: str = "front_left", **options: Any) -> Dict[str, Any]:
        """One image of the car with this id. Ids never change, so they are safe to store."""
        return self._get("id", car_id, view, **options)

    # Reference data

    def all_colors(self) -> List[Dict[str, Any]]:
        """Every paint color with ``color_id``, ``color_name`` and ``color_make``."""
        return self._list("colors", "colors")

    def error_notes(self) -> Dict[str, str]:
        """What the codes in ``errornotes`` mean."""
        return self._get("errornotes").get("errornotes") or {}

    def me(self) -> Dict[str, Any]:
        """What this API key may do."""
        return self._get("me")

    # Requests

    def request(self, path: str, params: Optional[Mapping[str, Any]] = None) -> Any:
        """GET any path of the API and return the parsed JSON, for example ``"/api/options"``."""
        query = {name: _as_text(value) for name, value in (params or {}).items() if value is not None}
        url = self.base_url + path + (f"?{urlencode(query, quote_via=quote)}" if query else "")
        headers = {
            "x-api-key": self._api_key,
            "accept": "application/json",
            "user-agent": f"vehicleimagery-python/{__version__}",
        }
        attempt = 0
        while True:
            try:
                with urlopen(Request(url, headers=headers), timeout=self.timeout) as response:
                    return json.loads(response.read())
            except HTTPError as error:
                with error:
                    problem = error_from_response(error.code, _parse(error.read()))
                if attempt >= self.max_retries or not (error.code == 429 or error.code >= 500):
                    raise problem from None
            except (URLError, TimeoutError, ConnectionError) as error:
                if attempt >= self.max_retries:
                    reason = getattr(error, "reason", None) or error
                    raise APIConnectionError(f"No answer from {self.base_url}: {reason}") from error
            pause = min(8.0, 0.5 * 2**attempt)
            time.sleep(pause / 2 + random.random() * pause / 2)
            attempt += 1

    def _get(self, *parts: Part, **params: Any) -> Dict[str, Any]:
        path = "/api/" + "/".join(quote(str(part), safe="") for part in parts)
        body = self.request(path, params)
        # The API wraps a car in a list with one entry.
        if isinstance(body, list):
            body = body[0] if body else {}
        return body if isinstance(body, dict) else {}

    def _list(self, field: str, *parts: Part) -> List[Any]:
        return self._get(*parts).get(field) or []


def _as_text(value: Any) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _parse(raw: bytes) -> Any:
    try:
        return json.loads(raw)
    except ValueError:
        return None
