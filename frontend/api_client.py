"""HTTP client for the application's own FastAPI service."""

from typing import Any

import httpx


class BackendClient:
    def __init__(self, base_url: str, timeout: float = 8.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get(self, path: str, **kwargs: Any) -> Any:
        return self._request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self._request("POST", path, **kwargs)

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.request(method, f"{self.base_url}{path}", **kwargs)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            raise RuntimeError("A szerver időtúllépéssel válaszolt.") from exc
        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json().get("detail", "Ismeretlen hiba")
            except ValueError:
                detail = exc.response.text[:200]
            raise RuntimeError(f"API-hiba ({exc.response.status_code}): {detail}") from exc
        except httpx.RequestError as exc:
            raise RuntimeError("A backend jelenleg nem érhető el.") from exc

