"""Teams adapter using Microsoft Teams SDK Python.

This is the new implementation for Story -1.4B, replacing the deprecated
Bot Framework SDK approach.

Uses Teams SDK v2.0.0 with:
- FastAPIAdapter for seamless FastAPI integration
- App class for Teams bot orchestration
- Automatic JWT verification
- Pydantic-based data structures
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Self

from microsoft_teams.api import MessageActivity
from microsoft_teams.apps import App, FastAPIAdapter

from .exceptions import PermanentError, TransientError
from .secrets import get_secrets


@dataclass
class TeamsMessage:
    """Normalized Teams message representation from Teams SDK Activity."""

    activity_id: str  # activity.id from Teams SDK
    conversation_id: str
    channel_id: str
    text: str
    sender_id: str  # aadObjectId if available, otherwise from.id
    sender_name: str
    timestamp: datetime
    reply_to_id: str | None = None
    mentions: list = None

    @classmethod
    def from_activity(cls, activity: MessageActivity) -> Self:
        """Create normalized message from Teams SDK MessageActivity.

        Args:
            activity: The Teams SDK MessageActivity.

        Returns:
            Normalized TeamsMessage.
        """
        # Get sender ID - prefer AAD object ID (canonical), fall back to ID
        sender_id = None
        if activity.from_:
            sender_id = (
                activity.from_.aad_object_id
                if activity.from_.aad_object_id
                else activity.from_.id
            )

        # Get conversation ID from conversation object
        conversation_id = ""
        if activity.conversation:
            conversation_id = activity.conversation.id or ""

        return cls(
            activity_id=activity.id or "",
            conversation_id=conversation_id,
            channel_id=activity.channel_id or "",
            text=activity.text or "",
            sender_id=sender_id or "",
            sender_name=activity.from_.name if activity.from_ and activity.from_.name else "Unknown",
            timestamp=activity.timestamp if activity.timestamp else datetime.now(UTC),
            reply_to_id=activity.reply_to_id,
            mentions=[],
        )


@dataclass
class RenderedTeamsMessage:
    """Message formatted for posting to Teams.

    Note: In Teams SDK v2, we use ctx.send() and ctx.reply() methods
    rather than direct API calls. This dataclass exists for compatibility
    with the Conduit relay engine's interface.
    """

    text: str  # Plain text content
    conversation_id: str  # Target conversation
    reply_to_id: str | None = None  # If replying to a thread
    is_reply: bool = False  # True if using ctx.reply() instead of ctx.send()


class TeamsSDKApp:
    """Wrapper around Teams SDK App for Conduit integration.

    This wraps the Teams SDK's App class and provides Conduit-specific
    interfaces for message handling and posting.

    Usage:
        # In main.py, wrap existing FastAPI app
        teams_app = TeamsSDKApp(fastapi_app=current_app)

        # The app is initialized with FastAPI routes registered
        await teams_app.initialize()
    """

    def __init__(self, fastapi_app, message_handler=None):
        """Initialize Teams SDK app.

        Args:
            fastapi_app: Existing FastAPI application.
            message_handler: Optional async function to call for each message.
                            Signature: async handler(normalized_message: TeamsMessage)
        """
        secrets = get_secrets()

        self.app_id = secrets.get_secret("teams.app_id")
        self.app_secret = secrets.get_secret("teams.app_password")
        self.tenant_id = secrets.get_secret("teams.tenant_id")
        self.message_handler = message_handler

        # Store the bot ID for loop prevention
        self.bot_id = self.app_id

        # Wrap FastAPI app with FastAPIAdapter
        self.adapter = FastAPIAdapter(app=fastapi_app)

        # Create Teams SDK App
        self.app = App(
            client_id=self.app_id,
            client_secret=self.app_secret,
            tenant_id=self.tenant_id,
            http_server_adapter=self.adapter,
            messaging_endpoint="/api/webhooks/teams",
        )

        # Register default message handler
        @self.app.on_message
        async def _default_message_handler(ctx):
            await self._handle_incoming_message(ctx)

    async def initialize(self):
        """Initialize the Teams SDK app.

        This registers the webhook routes with FastAPI.
        Call this after creating the TeamsSDKApp instance.
        """
        await self.app.initialize()

    async def _handle_incoming_message(self, ctx):
        """Internal handler for incoming Teams messages.

        This method is called by the Teams SDK for each message.

        Args:
            ctx: ActivityContext[MessageActivity] from Teams SDK.
        """
        import structlog

        logger = structlog.get_logger(__name__)

        activity = ctx.activity

        # Loop prevention: skip messages from our own bot
        if self._is_bot_message(ctx):
            logger.info("teams_message_skipped_bot", activity_id=activity.id)
            return

        # Create normalized message
        normalized = TeamsMessage.from_activity(activity)

        logger.info(
            "teams_message_received",
            activity_id=normalized.activity_id,
            conversation_id=normalized.conversation_id,
            sender_id=normalized.sender_id,
            sender_name=normalized.sender_name,
            text_length=len(normalized.text),
        )

        # Call external handler if registered
        if self.message_handler:
            await self.message_handler(normalized, ctx)

    def _is_bot_message(self, ctx) -> bool:
        """Check if message is from our own bot (loop prevention).

        Args:
            ctx: ActivityContext from Teams SDK.

        Returns:
            True if message is from this bot, False otherwise.
        """
        # Compare sender ID with bot ID
        # In Teams SDK, activity.recipient.id is the bot's ID
        if ctx.activity.recipient and ctx.activity.from_:
            return ctx.activity.from_.id == ctx.activity.recipient.id

        return False


class TeamsAdapterV2:
    """Teams adapter for Conduit bridge (Teams SDK v2 version).

    This is the main interface for Conduit to interact with Teams.
    It handles both ingress (receiving messages) and egress (posting messages).

    Usage:
        # In main.py
        from bridge.teams_adapter_v2 import TeamsAdapterV2
        from bridge.main import app

        teams_adapter = TeamsAdapterV2()
        await teams_adapter.initialize(app)

        # Configure message handler
        async def my_handler(message: TeamsMessage, ctx):
            # Process message
            pass

        teams_adapter.set_message_handler(my_handler)
    """

    def __init__(self):
        """Initialize the Teams adapter."""
        self.app: TeamsSDKApp | None = None
        self.message_handler = None

    async def initialize(self, fastapi_app, message_handler=None):
        """Initialize the adapter with a FastAPI app.

        Args:
            fastapi_app: The FastAPI application to wrap.
            message_handler: Optional async function to call for each message.
                            Signature: async handler(normalized_message: TeamsMessage, ctx: ActivityContext)
        """
        self.app = TeamsSDKApp(fastapi_app, message_handler=message_handler)
        await self.app.initialize()
        self.message_handler = message_handler

        import structlog

        logger = structlog.get_logger(__name__)
        logger.info(
            "teams_adapter_initialized",
            bot_id=self.app.bot_id,
            messaging_endpoint="/api/webhooks/teams",
        )

    def set_message_handler(self, handler):
        """Set an external message handler.

        Args:
            handler: Async function with signature:
                    async handler(normalized_message: TeamsMessage, ctx: ActivityContext)
        """
        self.message_handler = handler
        if self.app:
            self.app.message_handler = handler

    async def parse_activity(self, activity: dict) -> TeamsMessage | None:
        """Parse a raw Teams activity dict into a normalized message.

        This is primarily for testing. In production, the Teams SDK
        handles parsing automatically via the @app.on_message decorator.

        Args:
            activity: Raw activity dict from Teams webhook.

        Returns:
            Normalized TeamsMessage, or None if not a message activity.
        """
        # This is a placeholder - in practice, the Teams SDK handles parsing
        # For testing, we'd need to manually deserialize
        return None

    async def post_message(self, rendered: RenderedTeamsMessage, ctx=None) -> str:
        """Post a message to Teams.

        Uses Teams SDK's ctx.send() or ctx.reply() methods.

        Args:
            rendered: The rendered message to post.
            ctx: ActivityContext from Teams SDK (required for posting).
                 This is passed by the message handler when responding to an event.

        Returns:
            The activity ID of the posted message.

        Raises:
            PermanentError: For non-retryable errors.
            TransientError: For retryable errors.
        """
        import structlog

        logger = structlog.get_logger(__name__)

        if ctx is None:
            raise PermanentError("ActivityContext required for posting to Teams")

        try:
            if rendered.is_reply and rendered.reply_to_id:
                # Reply to existing thread
                await ctx.reply(rendered.text)
                logger.info(
                    "teams_message_replied",
                    reply_to_id=rendered.reply_to_id,
                    text_length=len(rendered.text),
                )
            else:
                # Send new message
                await ctx.send(rendered.text)
                logger.info(
                    "teams_message_sent",
                    conversation_id=rendered.conversation_id,
                    text_length=len(rendered.text),
                )

            # Note: ctx.send() and ctx.reply() don't return the activity ID
            # The activity is queued and sent asynchronously
            # For v1, we'll use a hash or placeholder for tracking
            # In production, we'd need to read back the message or use a different approach
            import hashlib

            msg_hash = hashlib.sha256(rendered.text.encode()).hexdigest()[:16]
            activity_id = f"tsk-{datetime.now(UTC).timestamp()}-{msg_hash}"

            return activity_id

        except Exception as e:
            logger.exception("teams_post_error", error=str(e))

            # Classify error type
            # Note: Teams SDK may raise different exceptions than httpx
            # We'll classify based on error message content
            error_str = str(e).lower()

            if any(code in error_str for code in ("401", "403", "404", "unauthorized", "forbidden")):
                raise PermanentError(f"Teams API error: {e}") from e
            elif any(code in error_str for code in ("429", "rate limit")):
                raise TransientError(f"Teams rate limited: {e}") from e
            elif any(code in error_str for code in ("500", "502", "503", "timeout")):
                raise TransientError(f"Teams server error: {e}") from e
            else:
                # Default to transient for unknown errors
                raise TransientError(f"Teams error: {e}") from e

    def is_bot_message(self, normalized: TeamsMessage) -> bool:
        """Check if a normalized message is from our own bot.

        Args:
            normalized: The normalized TeamsMessage.

        Returns:
            True if message is from this bot, False otherwise.
        """
        if self.app is None:
            return False

        # Compare sender ID with bot ID
        return normalized.sender_id == self.app.bot_id
