"""Maintenance-only configuration."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class MaintenanceSettings(BaseSettings):
    render_api_key: str = ""
    render_owner_id: str = ""
    render_region: str = "frankfurt"
    render_postgres_plan: str = "free"
    render_postgres_version: str = "17"
    source_database_id: str = ""
    render_backend_service_id: str = ""
    render_backend_env_key: str = "DATABASE_URL"
    render_maintenance_env_key: str = "MAINTENANCE_MODE"
    database_url: str = "sqlite:///./room_booking.db"
    backend_url: str = "http://127.0.0.1:8000"
    rotation_approved: bool = False
    rotation_resource_confirmation: str = ""
    rotation_delete_old_allowed: bool = False
    check_interval_minutes: int = 60
    expiry_threshold_days: int = 3
    maintenance_backup_dir: Path = Path("backups")
    maintenance_state_file: Path = Path("maintenance/state/rotation.json")
    maintenance_lock_file: Path = Path("maintenance/state/write_lock")
    maintenance_key: str = "change-this-long-local-key"
    single_instance_quota: bool = True
    validation_database_url: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

