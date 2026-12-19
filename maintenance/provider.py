"""Render API adapter and service-facing exception."""

from datetime import UTC, datetime
import logging
from typing import Any
import asyncio

import httpx

logger = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    def __init__(self, message: str, *, permanent: bool = False):
        super().__init__(message)
        self.permanent = permanent


class RenderProvider:
    BASE_URL = "https://api.render.com/v1"

    def __init__(self, api_key: str, timeout: float = 30.0):
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            timeout=timeout,
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        retryable: bool | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if retryable is None:
            retryable = method.upper() in {"GET", "HEAD", "OPTIONS"}
        attempts = 3 if retryable else 1
        for attempt in range(attempts):
            try:
                response = await self.client.request(method, path, **kwargs)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < attempts - 1:
                        logger.warning(
                            "Transient Render response %s, retry %s",
                            response.status_code,
                            attempt + 1,
                        )
                        continue
                response.raise_for_status()
                return response.json() if response.content else {}
            except httpx.TimeoutException as exc:
                if attempt < attempts - 1:
                    continue
                raise ProviderError("Render API időtúllépés; biztonságos egyeztetés szükséges") from exc
            except httpx.HTTPStatusError as exc:
                permanent = exc.response.status_code in {401, 403, 404, 422}
                raise ProviderError(
                    f"Render API hiba {exc.response.status_code}: {exc.response.text[:300]}",
                    permanent=permanent,
                ) from exc
            except httpx.RequestError as exc:
                if attempt < attempts - 1:
                    continue
                raise ProviderError(f"Render hálózati hiba: {exc}") from exc
        raise AssertionError("unreachable")

    async def get_database(self, database_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/postgres/{database_id}")

    async def find_database_by_name(
        self, owner_id: str, name: str
    ) -> list[dict[str, Any]]:
        page = await self._request(
            "GET", "/postgres", params={"ownerId": owner_id, "name": name}
        )
        items = page if isinstance(page, list) else page.get("postgres", [])
        return [item for item in items if item.get("name") == name]

    async def get_connection_info(self, database_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/postgres/{database_id}/connection-info")

    async def create_database(
        self,
        *,
        owner_id: str,
        name: str,
        plan: str,
        region: str,
        version: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/postgres",
            json={
                "ownerId": owner_id,
                "name": name,
                "plan": plan,
                "region": region,
                "version": version,
                "ipAllowList": [
                    {
                        "cidrBlock": "0.0.0.0/0",
                        "description": "Temporary external rotation access",
                    }
                ],
            },
        )

    async def enable_database_external_access(self, database_id: str) -> None:
        await self._request(
            "PATCH",
            f"/postgres/{database_id}",
            json={
                "ipAllowList": [
                    {
                        "cidrBlock": "0.0.0.0/0",
                        "description": "Temporary external rotation access",
                    }
                ]
            },
        )

    async def disable_database_external_access(self, database_id: str) -> None:
        await self._request(
            "PATCH",
            f"/postgres/{database_id}",
            json={"ipAllowList": []},
        )

    async def delete_database(self, database_id: str) -> None:
        await self._request("DELETE", f"/postgres/{database_id}")

    async def wait_until_database_deleted(
        self, database_id: str, timeout_seconds: int = 900
    ) -> None:
        deadline = datetime.now(UTC).timestamp() + timeout_seconds
        while datetime.now(UTC).timestamp() < deadline:
            try:
                item = await self.get_database(database_id)
            except ProviderError as exc:
                if "404" in str(exc):
                    return
                raise
            if str(item.get("status", "")).lower() == "deleted":
                return
            await asyncio.sleep(10)
        raise ProviderError("Az adatbázis törlésének ellenőrzése időtúllépett")

    async def update_backend_database_url(
        self, service_id: str, key: str, value: str
    ) -> None:
        await self.update_backend_environment(service_id, key, value)

    async def update_backend_environment(
        self, service_id: str, key: str, value: str
    ) -> None:
        await self._request(
            "PUT",
            f"/services/{service_id}/env-vars/{key}",
            json={"value": value},
        )

    async def create_deploy(self, service_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/services/{service_id}/deploys",
            json={"clearCache": "do_not_clear"},
        )

    async def get_deploy(self, service_id: str, deploy_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/services/{service_id}/deploys/{deploy_id}")

    async def wait_until_database_ready(
        self, database_id: str, timeout_seconds: int = 900
    ) -> dict[str, Any]:
        deadline = datetime.now(UTC).timestamp() + timeout_seconds
        while datetime.now(UTC).timestamp() < deadline:
            item = await self.get_database(database_id)
            status = str(item.get("status", "")).lower()
            if status in {"available", "ready"}:
                return item
            if status in {"failed", "deleting", "deleted"}:
                raise ProviderError(f"Az adatbázis hibás állapotba került: {status}")
            await asyncio.sleep(10)
        raise ProviderError("Az adatbázis létrehozása időtúllépett")

