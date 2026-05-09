"""Secret store abstraction."""

import os
from typing import Protocol, runtime_checkable

from pydantic import BaseModel


class SlackSecrets(BaseModel):
    """Slack secrets."""

    signing_secret: str
    client_id: str
    client_secret: str
    bot_token: str | None = None


class TeamsSecrets(BaseModel):
    """Teams secrets."""

    app_id: str
    app_password: str
    tenant_id: str


class AdminSecrets(BaseModel):
    """Admin UI secrets."""

    oidc_client_secret: str


class AWSSecrets(BaseModel):
    """AWS credentials for Secrets Manager."""

    access_key_id: str
    secret_access_key: str
    region: str = "us-east-2"


class AllSecrets(BaseModel):
    """All secrets for the bridge."""

    slack: SlackSecrets
    teams: TeamsSecrets
    admin: AdminSecrets
    aws: AWSSecrets | None = None


@runtime_checkable
class SecretStore(Protocol):
    """Protocol for secret store backends."""

    def get_secret(self, key: str) -> str:
        """Get a secret value by key.

        Args:
            key: The secret key.

        Returns:
            The secret value.

        Raises:
            KeyError: If the secret is not found.
        """
        ...

    def get_all_secrets(self) -> AllSecrets:
        """Get all secrets as a structured object.

        Returns:
            AllSecrets object containing all bridge secrets.

        Raises:
            ValueError: If any required secrets are missing.
        """
        ...

    def health_check(self) -> bool:
        """Check if the secret store is accessible.

        Returns:
            True if healthy, False otherwise.
        """
        ...


class FileSecretStore:
    """File-based secret store using YAML."""

    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self._cache: AllSecrets | None = None
        self._load()

    def _load(self) -> None:
        """Load secrets from file."""
        import yaml

        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Secrets file not found: {self.file_path}")

        with open(self.file_path) as f:
            secrets_dict = yaml.safe_load(f) or {}

        # Parse sections into secret models
        slack_secrets = SlackSecrets(**secrets_dict.get("slack", {}))
        teams_secrets = TeamsSecrets(**secrets_dict.get("teams", {}))
        admin_secrets = AdminSecrets(**secrets_dict.get("admin", {}))
        aws_secrets = None

        if "aws" in secrets_dict:
            aws_secrets = AWSSecrets(**secrets_dict["aws"])

        self._cache = AllSecrets(
            slack=slack_secrets,
            teams=teams_secrets,
            admin=admin_secrets,
            aws=aws_secrets,
        )

    def get_secret(self, key: str) -> str:
        """Get a secret value by key."""
        dots = key.split(".")

        if len(dots) != 2:
            raise ValueError(f"Invalid secret key format: {key}")

        section, key_name = dots

        if self._cache is None:
            self._load()

        section_obj = getattr(self._cache, section, None)

        if section_obj is None:
            raise KeyError(f"Secret section not found: {section}")

        value = getattr(section_obj, key_name, None)

        if value is None:
            raise KeyError(f"Secret not found: {key}")

        return str(value)

    def get_all_secrets(self) -> AllSecrets:
        """Get all secrets as a structured object."""
        if self._cache is None:
            self._load()

        return self._cache

    def health_check(self) -> bool:
        """Check if the secret store is accessible."""
        try:
            return os.path.exists(self.file_path)
        except Exception:
            return False


class EnvSecretStore:
    """Environment variable based secret store."""

    def get_secret(self, key: str) -> str:
        """Get a secret value by key."""
        env_key = key.replace(".", "_").upper()
        value = os.getenv(env_key)

        if value is None:
            raise KeyError(f"Secret not found in environment: {env_key}")

        return value

    def get_all_secrets(self) -> AllSecrets:
        """Get all secrets as a structured object."""
        try:
            return AllSecrets(
                slack=SlackSecrets(
                    signing_secret=self.get_secret("slack.signing_secret"),
                    client_id=self.get_secret("slack.client_id"),
                    client_secret=self.get_secret("slack.client_secret"),
                    bot_token=os.getenv("SLACK_BOT_TOKEN"),
                ),
                teams=TeamsSecrets(
                    app_id=self.get_secret("teams.app_id"),
                    app_password=self.get_secret("teams.app_password"),
                    tenant_id=self.get_secret("teams.tenant_id"),
                ),
                admin=AdminSecrets(
                    oidc_client_secret=self.get_secret("admin.oidc_client_secret"),
                ),
                aws=None,
            )
        except KeyError as e:
            raise ValueError(f"Missing required secret: {e}") from e

    def health_check(self) -> bool:
        """Check if the secret store is accessible."""
        return True  # Environment is always accessible


class AWSSecretManagerStore:
    """AWS Secrets Manager based secret store."""

    def __init__(self, secret_name: str = "conduit/secrets", region: str = "us-east-2") -> None:
        self.secret_name = secret_name
        self.region = region
        self._client = None

    def _get_client(self):
        """Lazy load boto3 client."""
        import boto3

        if self._client is None:
            self._client = boto3.client(
                "secretsmanager",
                region_name=self.region,
            )

        return self._client

    def get_secret(self, key: str) -> str:
        """Get a secret value by key."""
        secrets = self.get_all_secrets()
        dots = key.split(".")

        if len(dots) != 2:
            raise ValueError(f"Invalid secret key format: {key}")

        section, key_name = dots
        section_obj = getattr(secrets, section, None)

        if section_obj is None:
            raise KeyError(f"Secret section not found: {section}")

        value = getattr(section_obj, key_name, None)

        if value is None:
            raise KeyError(f"Secret not found: {key}")

        return str(value)

    def get_all_secrets(self) -> AllSecrets:
        """Get all secrets as a structured object."""
        import json

        client = self._get_client()

        response = client.get_secret_value(SecretId=self.secret_name)

        if "SecretString" in response:
            secrets_dict = json.loads(response["SecretString"])
        else:
            raise ValueError("Secret does not contain a string value")

        return AllSecrets(**secrets_dict)

    def health_check(self) -> bool:
        """Check if the secret store is accessible."""
        try:
            self._get_client().describe_secret(SecretId=self.secret_name)
            return True
        except Exception:
            return False


def get_secret_store() -> SecretStore:
    """Get the configured secret store instance.

    Returns:
        A SecretStore implementation based on configuration.
    """
    from .config import get_settings

    settings = get_settings()

    backend = settings.secrets.backend

    if backend == "file":
        file_path = settings.secrets.path or "/etc/bridge/secrets.yaml"
        return FileSecretStore(file_path)
    elif backend == "env":
        return EnvSecretStore()
    elif backend == "aws_secrets_manager":
        return AWSSecretManagerStore()
    else:
        raise ValueError(f"Unknown secrets backend: {backend}")


# Global secret store instance
_secret_store: SecretStore | None = None


def get_secrets() -> SecretStore:
    """Get the global secret store instance.

    Returns:
        The global SecretStore instance.
    """
    global _secret_store

    if _secret_store is None:
        _secret_store = get_secret_store()

    return _secret_store
