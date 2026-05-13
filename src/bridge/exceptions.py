"""Custom exceptions for the bridge."""


class BridgeError(Exception):
    """Base exception for all bridge errors."""

    pass


class TransientError(BridgeError):
    """Exception for retryable/transient errors.

    These errors should trigger a retry with exponential backoff.
    Examples: rate limiting (429), server errors (5xx), network timeouts.
    """

    pass


class PermanentError(BridgeError):
    """Exception for non-retryable/permanent errors.

    These errors should dead-letter the event without retry.
    Examples: auth failure (401), forbidden (403), not found (404), bad request (400).
    """

    pass


class InvalidSignatureError(BridgeError):
    """Raised when webhook signature verification fails."""

    pass


class ChannelNotMappedError(BridgeError):
    """Raised when a channel is not mapped in channel_map."""

    pass


class IdentityNotMappedError(BridgeError):
    """Raised when an identity is not mapped (if policy requires mapping)."""

    pass


class SlackAPIError(BridgeError):
    """Raised for Slack API errors."""

    pass


class TeamsAPIError(BridgeError):
    """Raised for Teams API errors."""

    pass


class DatabaseError(BridgeError):
    """Raised for database errors."""

    pass


class ConfigError(BridgeError):
    """Raised for configuration errors."""

    pass
