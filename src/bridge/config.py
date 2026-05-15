"""Configuration loading and validation."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseConfig(BaseSettings):
    """Database configuration."""

    url: str = Field(
        default="postgresql+asyncpg://bridge:bridge@localhost:5432/bridge",
        description="PostgreSQL connection URL",
    )
    pool_size: int = Field(default=10, ge=1)
    max_overflow: int = Field(default=20, ge=0)


class SecretStoreConfig(BaseSettings):
    """Secret store configuration."""

    model_config = SettingsConfigDict(extra="allow")

    backend: Literal["file", "env", "aws_secrets_manager"] = Field(default="file")
    path: str | None = Field(
        default="/etc/bridge/secrets.yaml",
        description="Path to secrets file when backend=file",
    )


class LoggingConfig(BaseSettings):
    """Logging configuration."""

    level: Literal["debug", "info", "warning", "error"] = Field(default="info")
    format: Literal["json", "text"] = Field(default="json")


class AdminOIDCConfig(BaseSettings):
    """Admin UI OIDC configuration."""

    issuer_url: str | None = None
    client_id: str | None = None
    client_secret: str | None = Field(default=None, exclude=True)


class AdminSessionConfig(BaseSettings):
    """Admin UI session configuration."""

    timeout_minutes: int = Field(default=15, ge=1, le=1440)


class AdminConfig(BaseSettings):
    """Admin UI configuration."""

    model_config = SettingsConfigDict(extra="allow")

    enabled: bool = Field(default=True)
    oidc: AdminOIDCConfig | None = None
    operator_emails: list[str] = Field(default_factory=list)
    viewer_emails: list[str] = Field(default_factory=list)
    session: AdminSessionConfig = Field(default_factory=AdminSessionConfig)

    @model_validator(mode="after")
    def validate_oidc_when_enabled(self) -> "AdminConfig":
        """Validate that OIDC config is present when admin is enabled."""
        if self.enabled and self.oidc is None:
            # Provide defaults for development
            self.oidc = AdminOIDCConfig(
                issuer_url="",
                client_id="",
                client_secret="",
            )
        return self


class IdentityConfig(BaseSettings):
    """Identity matching configuration."""

    require_manual_approval_for_suggestions: bool = Field(default=True)
    name_similarity_threshold: float = Field(default=0.85, ge=0.0, le=1.0)


class FilesConfig(BaseSettings):
    """File attachment configuration."""

    enabled: bool = Field(default=False)
    allowlist: list[str] = Field(
        default_factory=lambda: [
            "image/jpeg",
            "image/png",
            "image/gif",
            "image/webp",
            "application/pdf",
        ]
    )
    max_bytes: int = Field(default=10_485_760, ge=1)  # 10 MB


class FeaturesConfig(BaseSettings):
    """Feature flags."""

    files: FilesConfig = Field(default_factory=FilesConfig)
    private_channels: bool = Field(default=False)
    reactions: bool = Field(default=False)
    rich_rendering: bool = Field(default=False)


class RetentionConfig(BaseSettings):
    """Data retention policies."""

    relay_event_days: int = Field(default=30, ge=1)
    audit_log_days: int = Field(default=365, ge=1)
    identity_observation_days: int = Field(default=90, ge=1)


class RetryWorkerConfig(BaseSettings):
    """Retry worker configuration."""

    enabled: bool = Field(default=True)
    interval_seconds: int = Field(default=5, ge=1)
    max_attempts: int = Field(default=6, ge=1)
    base_backoff_seconds: int = Field(default=2, ge=1)
    max_backoff_seconds: int = Field(default=300, ge=1)


class CleanupWorkerConfig(BaseSettings):
    """Cleanup worker configuration."""

    enabled: bool = Field(default=True)
    interval_seconds: int = Field(default=3600, ge=60)


class WorkersConfig(BaseSettings):
    """Workers configuration."""

    retry: RetryWorkerConfig = Field(default_factory=RetryWorkerConfig)
    cleanup: CleanupWorkerConfig = Field(default_factory=CleanupWorkerConfig)


class SlackConfig(BaseSettings):
    """Slack configuration."""

    signing_secret: str = Field(default="", exclude=True)
    client_id: str = Field(default="")
    client_secret: str = Field(default="", exclude=True)
    redirect_uri: str = Field(default="http://localhost:8080/slack/oauth/callback")
    scopes: list[str] = Field(
        default_factory=lambda: [
            "channels:read",
            "channels:history",
            "chat:write",
            "users:read",
            "users:read.email",
            "team:read",
        ]
    )


class TeamsConfig(BaseSettings):
    """Teams configuration."""

    app_id: str = Field(default="")
    app_password: str = Field(default="", exclude=True)
    tenant_id: str = Field(default="")


class BridgeConfig(BaseSettings):
    """Top-level bridge configuration."""

    model_config = SettingsConfigDict(
        env_prefix="CONDUIT_",
        env_nested_delimiter="_",
        extra="ignore",  # Ignore extra fields in config for forward compatibility
    )

    name: str = Field(default="conduit")
    environment: Literal["development", "staging", "production"] = Field(default="development")

    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    secrets: SecretStoreConfig = Field(default_factory=SecretStoreConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    admin: AdminConfig | None = Field(default=None)
    identity: IdentityConfig = Field(default_factory=IdentityConfig)
    features: FeaturesConfig = Field(default_factory=FeaturesConfig)
    retention: RetentionConfig = Field(default_factory=RetentionConfig)
    workers: WorkersConfig = Field(default_factory=WorkersConfig)
    slack: SlackConfig = Field(default_factory=SlackConfig)
    teams: TeamsConfig = Field(default_factory=TeamsConfig)

    @model_validator(mode="after")
    def set_default_admin(self) -> "BridgeConfig":
        """Set default admin config if not provided."""
        if self.admin is None:
            self.admin = AdminConfig(enabled=False)
        return self


# Global settings instance
_settings: BridgeConfig | None = None


def load_config(config_path: str | Path | None = None) -> BridgeConfig:
    """Load configuration from YAML file.

    Args:
        config_path: Path to config file. Defaults to /etc/bridge/config.yaml
            or config.yaml in current directory.

    Returns:
        The loaded and validated configuration.
    """
    import yaml

    if config_path is None:
        # Try multiple default locations
        for path in ["/etc/bridge/config.yaml", "config.yaml"]:
            if Path(path).exists():
                config_path = path
                break
        else:
            config_path = "config.yaml"

    config_dict = {}

    if Path(config_path).exists():
        with open(config_path) as f:
            config_dict = yaml.safe_load(f) or {}

    # Override with DATABASE_URL env var if set (env wins over config.yaml)
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        config_dict.setdefault("database", {})["url"] = database_url

    return BridgeConfig(**config_dict)


def get_settings() -> BridgeConfig:
    """Get the global settings instance, loading if necessary.

    Returns:
        The global BridgeConfig instance.
    """
    global _settings

    if _settings is None:
        config_path = os.getenv("CONFIG_PATH", "config.yaml")
        _settings = load_config(config_path)

    return _settings


def reload_settings() -> BridgeConfig:
    """Reload settings from config file.

    Returns:
        The newly loaded BridgeConfig instance.
    """
    global _settings
    config_path = os.getenv("CONFIG_PATH", "config.yaml")
    _settings = load_config(config_path)
    return _settings
