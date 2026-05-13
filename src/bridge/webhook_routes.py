"""Webhook routes for Slack ingress.

Note: Teams webhook is handled automatically by Teams SDK FastAPIAdapter at /api/webhooks/teams.
This file only handles Slack webhooks now (Story -1.4B migration).
"""

import structlog
from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel
from slack_sdk.signature import SignatureVerifier

from .config import get_settings
from .secrets import get_secrets

logger = structlog.get_logger(__name__)

router = APIRouter()


class SlackChallengeResponse(BaseModel):
    """Slack URL verification challenge response."""

    challenge: str


class HealthCheckResponse(BaseModel):
    """Health check response."""

    status: str
    details: dict[str, str]


@router.post(
    "/slack/webhook",
    tags=["webhooks"],
    summary="Slack Events API webhook endpoint",
)
async def slack_webhook(request: Request) -> Response:
    """Handle Slack Events API callbacks.

    Validates HMAC-SHA256 signature using Slack SDK SignatureVerifier and processes message events.

    Headers:
        X-Slack-Request-Timestamp: Unix timestamp
        X-Slack-Signature: v0=hash for verification
    """
    import json

    secrets = get_secrets()

    # Read raw body (must be bytes, not decoded for signature verification)
    body = await request.body()
    timestamp = request.headers.get("X-Slack-Request-Timestamp")
    signature = request.headers.get("X-Slack-Signature")

    if not timestamp or not signature:
        logger.error("slack_webhook_missing_headers")
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

    # Verify signature using Slack SDK's SignatureVerifier
    slack_signing_secret = secrets.get_secret("slack.signing_secret")

    verifier = SignatureVerifier(signing_secret=slack_signing_secret)
    is_valid = verifier.is_valid(
        body=body,
        timestamp=timestamp,
        signature=signature,
    )

    if not is_valid:
        logger.error("slack_webhook_invalid_signature", timestamp=timestamp)
        return Response(status_code=status.HTTP_401_UNAUTHORIZED)

    # Parse payload
    payload = json.loads(body.decode("utf-8"))

    # Handle URL verification challenge (on app install)
    if payload.get("type") == "url_verification":
        challenge = payload.get("challenge")
        logger.info("slack_url_verification")
        return Response(
            content=json.dumps({"challenge": challenge}),
            media_type="application/json",
        )

    # Handle event callback
    if payload.get("type") == "event_callback":
        event = payload.get("event", {})
        event_type = event.get("type")
        event_id = payload.get("event_id")

        logger.info(
            "slack_event_received",
            event_type=event_type,
            event_id=event_id,
            channel=event.get("channel"),
            user=event.get("user") or event.get("bot_id"),
        )

        # TODO: Write to relay_event outbox for worker processing (Story 0.4)
        # TODO: Schedule background task to process event (Story 0.4)

        return Response(status_code=status.HTTP_200_OK)

    logger.warning("slack_webhook_unknown_type", payload_type=payload.get("type"))
    return Response(status_code=status.HTTP_400_BAD_REQUEST)


@router.get(
    "/slack/install",
    tags=["slack"],
    summary="Initiate Slack app OAuth installation flow",
)
async def slack_install(request: Request) -> dict:
    """Redirect to Slack OAuth authorize endpoint.

    Query params:
        redirect_uri: Where to redirect after OAuth (optional)
    """
    from urllib.parse import urlencode

    settings = get_settings()
    secrets = get_secrets()

    client_id = secrets.get_secret("slack.client_id")
    scopes = ",".join(settings.slack.scopes)
    redirect_uri = settings.slack.redirect_uri

    # Build OAuth URL
    params = {
        "client_id": client_id,
        "scope": scopes,
        "redirect_uri": redirect_uri,
    }

    oauth_url = f"https://slack.com/oauth/v2/authorize?{urlencode(params)}"

    logger.info("slack_install_initiated", client_id_prefix=client_id[:8])

    return {"authorization_url": oauth_url}


@router.get(
    "/slack/oauth/callback",
    tags=["slack"],
    summary="Handle Slack OAuth callback",
)
async def slack_oauth_callback(request: Request) -> dict:
    """Complete Slack app installation via OAuth.

    Stores bot token in secret store and fetches bot_id for loop prevention.

    Query params:
        code: OAuth grant code
        error: Error message if OAuth failed
    """
    from urllib.parse import parse_qs

    from .slack_adapter import SlackAdapter

    query = dict(parse_qs(request.url.query))

    # Check for OAuth error
    if "error" in query:
        error = query["error"][0]
        logger.error("slack_oauth_failed", error=error)
        return {"success": False, "error": error}

    if "code" not in query:
        logger.error("slack_oauth_missing_code")
        return {"success": False, "error": "Missing authorization code"}

    code = query["code"][0]

    # Exchange code for bot token using SlackAdapter
    secrets = get_secrets()
    client_id = secrets.get_secret("slack.client_id")
    client_secret = secrets.get_secret("slack.client_secret")
    redirect_uri = get_settings().slack.redirect_uri

    try:
        oauth_result = await SlackAdapter.exchange_oauth_code(
            client_id=client_id,
            client_secret=client_secret,
            code=code,
            redirect_uri=redirect_uri,
        )

        # Fetch bot_id via auth.test
        temp_adapter = SlackAdapter(
            signing_secret=secrets.get_secret("slack.signing_secret"),
            bot_token=oauth_result.bot_token,
        )
        bot_id, bot_user_id = await temp_adapter.fetch_bot_ids()

        logger.info(
            "slack_oauth_complete",
            team_id=oauth_result.team_id,
            team_name=oauth_result.team_name,
            bot_user_id=bot_user_id,
        )

        # TODO: Store bot_token, team_id, bot_id, bot_user_id in secret store or database

        return {
            "success": True,
            "team_id": oauth_result.team_id,
            "team_name": oauth_result.team_name,
            "bot_user_id": bot_user_id,
        }

    except Exception as e:
        logger.exception("slack_oauth_exception")
        return {"success": False, "error": str(e)}


@router.get(
    "/slack/install/health",
    tags=["slack"],
    summary="Health check for Slack webhook configuration",
)
async def slack_webhook_health() -> HealthCheckResponse:
    """Check if Slack webhook is properly configured.

    Returns the current webhook status.
    """
    secrets = get_secrets()

    checks = {}
    try:
        # Check if signing secret is configured
        slack_secret = secrets.get_secret("slack.signing_secret")
        if slack_secret:
            checks["signing_secret"] = "configured"
        else:
            checks["signing_secret"] = "missing"

        # Check if client credentials are configured
        client_id = secrets.get_secret("slack.client_id")
        if client_id:
            checks["client_credentials"] = "configured"
        else:
            checks["client_credentials"] = "missing"

    except Exception as e:
        checks["health_check_error"] = str(e)

    overall_status = "ok" if all(v == "configured" for v in checks.values()) else "not_configured"

    return HealthCheckResponse(status=overall_status, details=checks)
