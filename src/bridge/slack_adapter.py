"""Slack adapter for Conduit.

Handles:
- OAuth 2.0 callback and token storage
- Webhook signature verification
- Outbound message posting via chat.postMessage
- Loop prevention (bot message detection)
- Event parsing from Events API

Story -1.5 — Slack SDK spike.
"""

from dataclasses import dataclass
from typing import Literal

import structlog
from slack_sdk.signature import SignatureVerifier
from slack_sdk.web.async_client import AsyncWebClient

from .exceptions import PermanentError, TransientError

logger = structlog.get_logger(__name__)


@dataclass
class SlackMessage:
    """Normalized message from Slack Events API."""

    message_ts: str
    channel_id: str
    team_id: str
    user_id: str | None = None
    bot_id: str | None = None
    text: str = ""
    thread_ts: str | None = None
    channel_type: Literal["channel", "group", "im", "mpim"] = "channel"

    @property
    def is_bot_message(self) -> bool:
        """Check if this is a bot message (has bot_id)."""
        return self.bot_id is not None

    @property
    def is_threaded(self) -> bool:
        """Check if this is a threaded reply."""
        return self.thread_ts is not None


@dataclass
class RenderedSlackMessage:
    """Rendered message for posting to Slack (from Teams)."""

    text: str
    channel_id: str
    thread_ts: str | None = None

    @property
    def is_reply(self) -> bool:
        """Check if this is a reply to a previous message."""
        return self.thread_ts is not None


@dataclass
class OAuthResult:
    """Result of OAuth 2.0 token exchange."""

    bot_token: str
    team_id: str
    team_name: str | None = None
    bot_user_id: str | None = None
    bot_id: str | None = None
    user_id: str | None = None  # Installer's user ID
    user_token: str | None = None  # User token (rarely used)


class SlackAdapter:
    """Adapter for Slack API operations.

    Provides:
    - Webhook signature verification
    - Event parsing
    - Loop prevention
    - Outbound message posting
    - OAuth token exchange
    - User info lookup
    """

    def __init__(
        self,
        signing_secret: str,
        bot_token: str | None = None,
        bot_id: str | None = None,
        bot_user_id: str | None = None,
    ):
        """Initialize Slack adapter.

        Args:
            signing_secret: Slack app signing secret for webhook verification
            bot_token: Bot user OAuth token (xoxb-...)
            bot_id: Bot ID (from auth_test, e.g., B12345678)
            bot_user_id: Bot user ID (from auth_test, e.g., U12345678)
        """
        self.signing_secret = signing_secret
        self.bot_token = bot_token
        self.bot_id = bot_id
        self.bot_user_id = bot_user_id
        self.verifier = SignatureVerifier(signing_secret=signing_secret)
        self._client: AsyncWebClient | None = None

    @property
    def client(self) -> AsyncWebClient:
        """Get or create async WebClient."""
        if self._client is None:
            if self.bot_token is None:
                raise PermanentError(
                    "Slack bot token not set. Call initialize() or set bot_token first."
                )
            self._client = AsyncWebClient(token=self.bot_token)
        return self._client

    def initialize(
        self,
        bot_token: str,
        bot_id: str | None = None,
        bot_user_id: str | None = None,
    ) -> None:
        """Initialize adapter with bot credentials after OAuth.

        Args:
            bot_token: Bot user OAuth token from OAuth flow
            bot_id: Bot ID (optional, will fetch via auth_test if not provided)
            bot_user_id: Bot user ID (optional, will fetch via auth_test if not provided)
        """
        self.bot_token = bot_token

        if bot_id is None or bot_user_id is None:
            # Fetch via auth_test
            # Note: This must be called in async context; we'll defer to a separate method
            logger.info("slack_auth_test_deferred", action="call_fetch_bot_ids() in async context")
        else:
            self.bot_id = bot_id
            self.bot_user_id = bot_user_id

        # Reset client with new token
        self._client = None

    async def fetch_bot_ids(self) -> tuple[str, str]:
        """Fetch bot_id and bot_user_id via auth.test API.

        Returns:
            (bot_id, bot_user_id)

        Raises:
            PermanentError: If auth test fails
        """
        try:
            response = await self.client.auth_test()
            self.bot_id = response["bot_id"]
            self.bot_user_id = response["user_id"]

            logger.info(
                "slack_auth_test_success",
                bot_id=self.bot_id,
                bot_user_id=self.bot_user_id,
            )

            return self.bot_id, self.bot_user_id

        except Exception as e:
            logger.error("slack_auth_test_failed", error=str(e))
            raise PermanentError(f"Slack auth.test failed: {e}") from e

    def verify_webhook(
        self,
        raw_body: bytes,
        headers: dict[str, str | list[str]],
    ) -> bool:
        """Verify webhook signature.

        Args:
            raw_body: Raw request body bytes
            headers: Request headers (must include x-slack-request-timestamp and x-slack-signature)

        Returns:
            True if signature is valid
        """
        # normalize header keys to lowercase
        normalized_headers = {k.lower(): v for k, v in headers.items()}

        timestamp = normalized_headers.get("x-slack-request-timestamp")
        signature = normalized_headers.get("x-slack-signature")

        if not timestamp or not signature:
            logger.warning("slack_webhook_missing_headers", has_timestamp=bool(timestamp), has_signature=bool(signature))
            return False

        # Use SignatureVerifier which handles timestamp window and HMAC-SHA256
        is_valid = self.verifier.is_valid(
            body=raw_body,
            timestamp=timestamp,
            signature=signature,
        )

        if not is_valid:
            logger.warning("slack_webhook_invalid_signature", timestamp=timestamp)

        return is_valid

    @staticmethod
    def parse_event(payload: dict) -> SlackMessage | None:
        """Parse Events API payload into normalized message.

        Args:
            payload: Raw event JSON from Slack

        Returns:
            SlackMessage if event is a message, None otherwise
        """
        # URL verification (on install)
        if payload.get("type") == "url_verification":
            return None

        # Event callback
        event = payload.get("event", {})
        event_type = event.get("type")

        # Only handle message events
        if event_type != "message":
            return None

        # Skip message_changed, message_deleted, etc. for now (handled in Epic 2)
        if event.get("subtype") in ["message_changed", "message_deleted", "channel_join", "channel_leave"]:
            return None

        return SlackMessage(
            message_ts=event.get("ts", ""),
            channel_id=event.get("channel", ""),
            team_id=payload.get("team_id", ""),
            user_id=event.get("user"),
            bot_id=event.get("bot_id"),
            text=event.get("text", ""),
            thread_ts=event.get("thread_ts"),
            channel_type=from_slack_channel_type(event.get("channel_type", "channel")),
        )

    def is_bot_message(self, message: SlackMessage) -> bool:
        """Check if message is from this bot (loop prevention).

        Checks both bot_id (for bot messages) and user_id (for app-as-user messages).

        Args:
            message: Normalized Slack message

        Returns:
            True if message is from this bot
        """
        # Bot message (check against bot_id)
        if message.bot_id and self.bot_id:
            is_self = message.bot_id == self.bot_id
            if is_self:
                logger.debug("slack_loop_prevention_bot")
            return is_self

        # User message (check against bot_user_id for app-as-user)
        if message.user_id and self.bot_user_id:
            is_self = message.user_id == self.bot_user_id
            if is_self:
                logger.debug("slack_loop_prevention_user")
            return is_self

        return False

    async def post_message(
        self,
        channel_id: str,
        text: str,
        thread_ts: str | None = None,
    ) -> tuple[bool, str | None]:
        """Post message to Slack channel.

        Args:
            channel_id: Slack channel ID
            text: Message text
            thread_ts: Optional parent message timestamp for threaded reply

        Returns:
            (success, message_ts) where message_ts is the timestamp of the posted message

        Raises:
            PermanentError: For auth, channel not found, not in channel errors
            TransientError: For rate limits, server errors
        """
        try:
            response = await self.client.chat_postMessage(
                channel=channel_id,
                text=text,
                thread_ts=thread_ts,
            )

            if not response.get("ok"):
                error = response.get("error", "unknown")
                logger.error("slack_post_message_failed", error=error, channel_id=channel_id)

                # Permanent errors
                if error in ["not_authed", "invalid_auth", "account_inactive", "channel_not_found", "not_in_channel"]:
                    raise PermanentError(f"Slack post_message failed: {error}")

                # Transient errors
                if error in ["ratelimited", "server_error"]:
                    raise TransientError(f"Slack post_message failed: {error}")

                raise PermanentError(f"Slack post_message failed: {error}")

            message_data = response.get("message")
            message_ts = message_data.get("ts") if message_data else None
            logger.info(
                "slack_post_message_success",
                channel_id=channel_id,
                message_ts=message_ts,
                is_reply=bool(thread_ts),
            )

            return True, message_ts

        except PermanentError:
            raise
        except TransientError:
            raise
        except Exception as e:
            logger.exception("slack_post_message_exception", channel_id=channel_id)
            raise PermanentError(f"Slack post_message error: {e}") from e

    async def get_user_info(
        self,
        user_id: str,
        include_email: bool = False,
    ) -> dict[str, str | None]:
        """Get user information.

        Args:
            user_id: Slack user ID
            include_email: Whether to include email (requires users:read.email scope)

        Returns:
            User info dict with fields: id, name, real_name, email (if requested)

        Raises:
            PermanentError: If user not found or auth error
            TransientError: For transient API errors
        """
        try:
            response = await self.client.users_info(user=user_id, includes_profile=include_email)

            if not response.get("ok"):
                error = response.get("error", "unknown")
                logger.error("slack_user_info_failed", error=error, user_id=user_id)

                if error in ["user_not_found", "invalid_auth"]:
                    raise PermanentError(f"Slack user_info failed: {error}")

                raise TransientError(f"Slack user_info failed: {error}")

            user = response.get("user", {})
            profile = user.get("profile", {})

            result = {
                "id": user.get("id"),
                "name": user.get("name"),
                "real_name": user.get("real_name"),
                "email": profile.get("email") if include_email else None,
                "avatar_hash": profile.get("image_72", "").split("/")[-1],
            }

            logger.info("slack_user_info_success", user_id=user_id, has_email=bool(result["email"]))
            return result

        except (PermanentError, TransientError):
            raise
        except Exception as e:
            logger.exception("slack_user_info_exception", user_id=user_id)
            raise PermanentError(f"Slack user_info error: {e}") from e

    @staticmethod
    async def exchange_oauth_code(
        client_id: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
    ) -> OAuthResult:
        """Exchange OAuth authorization code for bot token.

        Args:
            client_id: Slack app client ID
            client_secret: Slack app client secret
            code: OAuth authorization code from Slack redirect
            redirect_uri: Redirect URI used in the OAuth flow

        Returns:
            OAuthResult with bot_token, team_id, bot_user_id, etc.

        Raises:
            PermanentError: If OAuth exchange fails
        """
        try:
            client = AsyncWebClient()  # No token needed for OAuth
            response = await client.oauth_v2_access(
                client_id=client_id,
                client_secret=client_secret,
                code=code,
                redirect_uri=redirect_uri,
            )

            if not response.get("ok"):
                error = response.get("error", "unknown")
                logger.error("slack_oauth_failed", error=error)
                raise PermanentError(f"Slack OAuth failed: {error}")

            team = response.get("team", {})
            installer = response.get("authed_user", {})

            result = OAuthResult(
                bot_token=response.get("access_token", ""),
                team_id=team.get("id", ""),
                team_name=team.get("name"),
                bot_user_id=response.get("bot_user_id"),
                user_id=installer.get("id"),
                user_token=installer.get("access_token"),
            )

            logger.info(
                "slack_oauth_success",
                team_id=result.team_id,
                team_name=result.team_name,
                bot_user_id=result.bot_user_id,
            )

            return result

        except PermanentError:
            raise
        except Exception as e:
            logger.exception("slack_oauth_exception")
            raise PermanentError(f"Slack OAuth error: {e}") from e


def from_slack_channel_type(type_str: str) -> Literal["channel", "group", "im", "mpim"]:
    """Convert Slack channel_type string to validated value."""
    mapping = {
        "channel": "channel",
        "group": "group",
        "im": "im",
        "mpim": "mpim",
    }
    return mapping.get(type_str, "channel")
