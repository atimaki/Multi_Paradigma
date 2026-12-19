"""Resumable orchestration for a provider-authorized database rotation."""

import asyncio
from datetime import UTC, datetime, timedelta
import logging
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import create_engine, text

from backend.database import normalize_database_url
from maintenance.backup import collect_snapshot, create_backup, restore_backup, verify_restore
from maintenance.config import MaintenanceSettings
from maintenance.provider import ProviderError, RenderProvider
from maintenance.state_store import StateStore

logger = logging.getLogger(__name__)


def rotation_decision(
    expires_at: datetime | None,
    now: datetime,
    threshold_days: int,
    *,
    approved: bool,
    resource_confirmation_matches: bool,
) -> tuple[bool, str]:
    """Return a safe maintenance decision; called with substituted provider data."""
    if not approved:
        return False, "nincs előzetes csereengedély"
    if not resource_confirmation_matches:
        return False, "az erőforrás-megerősítés nem egyezik"
    if expires_at is None:
        return False, "nincs megbízható lejárati időpont"
    expires_utc = expires_at.replace(tzinfo=UTC) if expires_at.tzinfo is None else expires_at.astimezone(UTC)
    if expires_utc > now.astimezone(UTC) + timedelta(days=threshold_days):
        return False, "a lejárat még nem esedékes"
    return True, "lejárat eléri a beállított küszöböt"


class RotationController:
    """One-at-a-time, durable-step cloud database replacement controller."""

    def __init__(
        self,
        settings: MaintenanceSettings,
        provider: RenderProvider,
        store: StateStore | None = None,
    ):
        self.settings = settings
        self.provider = provider
        self.store = store or StateStore(settings.maintenance_state_file)
        self.state = self.store.load()

    def _save(self, **changes: Any) -> None:
        self.state.update(changes)
        self.state["updated_at_utc"] = datetime.now(UTC).isoformat()
        self.store.save(self.state)

    async def check(self) -> bool:
        if not self.settings.render_api_key:
            logger.info("Render API check skipped: no credentials configured")
            return False
        self.validate_preconditions()
        database = await self.provider.get_database(self.settings.source_database_id)
        expiry = database.get("expiresAt") or database.get("expires_at")
        expires_at = datetime.fromisoformat(str(expiry).replace("Z", "+00:00")) if expiry else None
        should_rotate, reason = rotation_decision(
            expires_at,
            datetime.now(UTC),
            self.settings.expiry_threshold_days,
            approved=self.settings.rotation_approved,
            resource_confirmation_matches=(
                self.settings.rotation_resource_confirmation
                == self.settings.source_database_id
            ),
        )
        logger.info("Database status check: %s", reason)
        return should_rotate

    def validate_preconditions(self, *, for_rotation: bool = False) -> None:
        required = {"source database": self.settings.source_database_id}
        if for_rotation:
            required.update(
                {
                    "Render owner": self.settings.render_owner_id,
                    "backend service": self.settings.render_backend_service_id,
                    "backup directory": str(
                        self.settings.maintenance_backup_dir
                    ),
                }
            )
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ProviderError(
                f"Hiányzó karbantartási előfeltétel: {', '.join(missing)}", permanent=True
            )
        if (
            for_rotation
            and self.settings.rotation_resource_confirmation
            != self.settings.source_database_id
        ):
            raise ProviderError("A kijelölt erőforrás nincs egyértelműen megerősítve", permanent=True)

    async def _set_backend_write_lock(self, enabled: bool) -> None:
        await self.provider.update_backend_environment(
            self.settings.render_backend_service_id,
            self.settings.render_maintenance_env_key,
            "true" if enabled else "false",
        )
        deploy = await self.provider.create_deploy(
            self.settings.render_backend_service_id
        )
        self._save(
            deploy_id=deploy["id"],
            backend_write_lock=enabled,
        )
        await self._wait_for_deploy()

    async def _wait_for_deploy(self) -> None:
        deadline = datetime.now(UTC).timestamp() + 900
        while datetime.now(UTC).timestamp() < deadline:
            deploy = await self.provider.get_deploy(
                self.settings.render_backend_service_id, self.state["deploy_id"]
            )
            status = str(deploy.get("status", "")).lower()
            if status in {"live", "succeeded"}:
                return
            if status in {"failed", "canceled"}:
                raise ProviderError("A backend telepítése sikertelen")
            await asyncio.sleep(10)
        raise ProviderError("A backend telepítésének ellenőrzése időtúllépett")

    async def _wait_for_database_connectivity(
        self, database_url: str, timeout_seconds: int = 300
    ) -> None:
        deadline = datetime.now(UTC).timestamp() + timeout_seconds
        last_error: Exception | None = None
        while datetime.now(UTC).timestamp() < deadline:
            engine = create_engine(normalize_database_url(database_url))
            try:
                with engine.connect() as connection:
                    connection.execute(text("SELECT 1"))
                return
            except Exception as exc:
                last_error = exc
                logger.info(
                    "New database is not accepting SQL connections yet: %s",
                    type(exc).__name__,
                )
            finally:
                engine.dispose()
            await asyncio.sleep(10)
        raise ProviderError(
            "Az új adatbázis állapotjelzése elérhető, de az SQL-kapcsolat nem kész"
        ) from last_error

    async def rotate(self) -> None:
        self.validate_preconditions(for_rotation=True)
        if not self.settings.rotation_approved:
            raise ProviderError("A csere nem engedélyezett", permanent=True)
        if self.state.get("step") == "complete":
            logger.info("Last rotation already completed; no duplicate run")
            return

        source_id = self.settings.source_database_id
        source_url = self.settings.database_url
        step = self.state.get("step", "idle")

        if step in {"idle", "preflight"}:
            self._save(step="preflight", source_database_id=source_id)
            source_database = await self.provider.get_database(source_id)
            if not source_database.get("ipAllowList"):
                await self.provider.enable_database_external_access(source_id)
                source_database = await self.provider.wait_until_database_ready(
                    source_id
                )
            source_connection = await self.provider.get_connection_info(source_id)
            await self._wait_for_database_connectivity(
                source_connection["externalConnectionString"]
            )
            await self._set_backend_write_lock(True)
            lock_file = Path(self.settings.maintenance_lock_file)
            lock_file.parent.mkdir(parents=True, exist_ok=True)
            lock_file.write_text("database rotation active", encoding="utf-8")
            snapshot = collect_snapshot(source_url)
            backup_path, metadata = create_backup(
                source_url, self.settings.maintenance_backup_dir, source_id
            )
            self._save(
                step="backed_up",
                backup_path=str(backup_path),
                backup_metadata=metadata,
                source_snapshot=snapshot,
            )
            step = "backed_up"

        if self.state.get("step") == "backed_up" and self.settings.single_instance_quota:
            validation_url = self.settings.validation_database_url
            if not validation_url:
                raise ProviderError(
                    "Egyetlen példány kvótája mellett VALIDATION_DATABASE_URL szükséges",
                    permanent=True,
                )
            if not self.settings.rotation_delete_old_allowed:
                raise ProviderError(
                    "A konkrét forrás törlése nincs előzetesen engedélyezve",
                    permanent=True,
                )
            restore_backup(validation_url, Path(self.state["backup_path"]))
            if not verify_restore(
                self.state["source_snapshot"], collect_snapshot(validation_url)
            ):
                raise ProviderError("A törlés előtti próba-visszaállítás sikertelen")
            self._save(step="validated_for_quota")
            await self.provider.delete_database(source_id)
            self._save(step="source_deleting")
            await self.provider.wait_until_database_deleted(source_id)
            self._save(step="source_deleted")
            step = "source_deleted"

        if self.state.get("step") == "validated_for_quota":
            await self.provider.delete_database(source_id)
            self._save(step="source_deleting")
            await self.provider.wait_until_database_deleted(source_id)
            self._save(step="source_deleted")
            step = "source_deleted"

        if self.state.get("step") == "source_deleting":
            await self.provider.wait_until_database_deleted(source_id)
            self._save(step="source_deleted")
            step = "source_deleted"

        if step in {"backed_up", "source_deleted", "creating"}:
            candidate_id = self.state.get("candidate_database_id")
            if not candidate_id:
                name = self.state.get("creation_name")
                if not name:
                    name = f"booking-rotation-{datetime.now(UTC):%Y%m%d%H%M%S}"
                    self._save(step="creating", creation_name=name)
                else:
                    matches = await self.provider.find_database_by_name(
                        self.settings.render_owner_id, name
                    )
                    if len(matches) == 1:
                        candidate_id = str(matches[0]["id"])
                        self._save(candidate_database_id=candidate_id)
                    elif len(matches) > 1:
                        raise ProviderError(
                            "Több azonos nevű jelölt létezik; kézi egyeztetés szükséges",
                            permanent=True,
                        )
                try:
                    if not candidate_id:
                        created = await self.provider.create_database(
                            owner_id=self.settings.render_owner_id,
                            name=name,
                            plan=self.settings.render_postgres_plan,
                            region=self.settings.render_region,
                            version=self.settings.render_postgres_version,
                        )
                        candidate_id = str(created["id"])
                        self._save(candidate_database_id=candidate_id)
                except ProviderError:
                    logger.exception(
                        "Creation outcome unknown; the durable name supports reconciliation"
                    )
                    raise
            await self.provider.wait_until_database_ready(candidate_id)
            self._save(step="created")
            step = "created"

        if step in {"created", "restoring"}:
            candidate_id = self.state["candidate_database_id"]
            candidate = await self.provider.get_database(candidate_id)
            if not candidate.get("ipAllowList"):
                await self.provider.enable_database_external_access(candidate_id)
                await self.provider.wait_until_database_ready(candidate_id)
            connection = await self.provider.get_connection_info(candidate_id)
            target_url = connection["externalConnectionString"]
            await self._wait_for_database_connectivity(target_url)
            restore_backup(
                target_url, Path(self.state["backup_path"])
            )
            restored = collect_snapshot(target_url)
            if not verify_restore(
                self.state["source_snapshot"],
                restored,
                self.state["backup_metadata"]["verification_id"],
            ):
                raise ProviderError("A visszaállítás tartalmi ellenőrzése sikertelen")
            self._save(
                step="restored", candidate_url_verified=True
            )
            await self.provider.disable_database_external_access(candidate_id)
            step = "restored"

        if step in {"restored", "switching"}:
            self._save(step="switching")
            connection = await self.provider.get_connection_info(
                self.state["candidate_database_id"]
            )
            target_url = (
                connection.get("internalConnectionString")
                or connection["externalConnectionString"]
            )
            await self.provider.update_backend_database_url(
                self.settings.render_backend_service_id,
                self.settings.render_backend_env_key,
                target_url,
            )
            deploy = await self.provider.create_deploy(
                self.settings.render_backend_service_id
            )
            self._save(deploy_id=deploy["id"], step="deploying")
            step = "deploying"

        if step == "deploying":
            await self._wait_for_deploy()
            self._save(step="verifying", active_database_id=self.state["candidate_database_id"])

        if self.state.get("step") == "verifying":
            async with httpx.AsyncClient(timeout=15) as client:
                read_response = await client.get(
                    f"{self.settings.backend_url.rstrip('/')}/reservations"
                )
                read_response.raise_for_status()
                api_rows = read_response.json()
                source_rows = self.state["source_snapshot"]["records"]
                expected_keys = {
                    (row["id"], row["room"], row["title"], row["owner"])
                    for row in source_rows
                }
                actual_keys = {
                    (row["id"], row["room"], row["title"], row["owner"])
                    for row in api_rows
                }
                if actual_keys != expected_keys:
                    raise ProviderError("A backend API nem a teljes visszaállított adatot adja")
                probe_response = await client.post(
                    f"{self.settings.backend_url.rstrip('/')}/internal/maintenance/probe",
                    headers={"X-Maintenance-Key": self.settings.maintenance_key},
                )
                probe_response.raise_for_status()
            await self._set_backend_write_lock(False)
            Path(self.settings.maintenance_lock_file).unlink(missing_ok=True)
            self._save(
                step="complete",
                completed_at_utc=datetime.now(UTC).isoformat(),
                post_switch_api_count=len(api_rows),
                probe_write=probe_response.json(),
            )
            logger.info(
                "Rotation complete; active database %s",
                self.state["active_database_id"],
            )

