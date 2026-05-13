"""Smoke test for Slack SDK validation (Story -1.5).

This script validates that the Slack SDK Python approach works:
1. Slack SDK packages installed and importable
2. Can create SlackAdapter with signing secret
3. Can verify webhook signatures (valid and invalid cases)
4. Can parse Events API payloads
5. Can detect bot messages (loop prevention)
6. Can construct outbound messages
7. Integration with AsyncWebClient
8. OAuth flow preparation (config structure)
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

import structlog
from slack_sdk.signature import SignatureVerifier

from bridge.config import get_settings
from bridge.slack_adapter import (
    OAuthResult,
    RenderedSlackMessage,
    SlackAdapter,
    SlackMessage,
    from_slack_channel_type,
)

structlog.configure(processors=[structlog.processors.JSONRenderer()])
logger = structlog.get_logger(__name__)


async def test_slack_sdk_imports():
    """Test 1: Verify Slack SDK packages can be imported."""

    logger.info("test_1_start", test="slack_sdk_imports")

    import importlib.util

    try:
        # Verify slack_sdk package is installed
        spec = importlib.util.find_spec("slack_sdk")
        if spec is None:
            raise ImportError("slack_sdk package not found")

        # Verify key modules exist
        modules_to_check = [
            "slack_sdk.web.async_client",
            "slack_sdk.signature",
            "slack_sdk.errors",
        ]

        # Just verify each is importable by checking spec
        for module_name in modules_to_check:
            spec = importlib.util.find_spec(module_name)
            if spec is None:
                raise ImportError(f"{module_name} module not found")

        logger.info(
            "test_1_pass",
            test="slack_sdk_imports",
            modules_checked=modules_to_check,
        )
    except ImportError as e:
        logger.error("test_1_fail", test="slack_sdk_imports", error=str(e))
        raise


async def test_config_structure():
    """Test 2: Verify configuration structure is present for Slack."""

    logger.info("test_2_start", test="config_structure")

    settings = get_settings()

    assert hasattr(settings, "slack"), "Slack config missing"
    assert hasattr(settings.slack, "signing_secret"), "signing_secret config missing"
    assert hasattr(settings.slack, "client_id"), "client_id config missing"
    assert hasattr(settings.slack, "client_secret"), "client_secret config missing"

    logger.info(
        "test_2_pass",
        test="config_structure",
        has_client_id=settings.slack.client_id is not None,
        has_client_secret=settings.slack.client_secret is not None,
        scopes=settings.slack.scopes,
    )


async def test_signature_verifier():
    """Test 3: SignatureVerifier can detect valid and invalid signatures."""

    logger.info("test_3_start", test="signature_verifier")

    signing_secret = "test-secret-12345"

    verifier = SignatureVerifier(signing_secret=signing_secret)

    # Create a valid signature
    import hashlib
    import hmac
    import time

    timestamp = str(int(time.time()))
    body = "test-body"
    sig_basestring = f"v0:{timestamp}:{body}"
    expected_signature = "v0=" + hmac.new(
        signing_secret.encode(),
        sig_basestring.encode(),
        hashlib.sha256,
    ).hexdigest()

    # Test valid signature
    is_valid = verifier.is_valid(
        body=body.encode(),
        timestamp=timestamp,
        signature=expected_signature,
    )
    assert is_valid, "Valid signature rejected"

    # Test invalid signature
    is_invalid = verifier.is_valid(
        body=body.encode(),
        timestamp=timestamp,
        signature="v0=invalid",
    )
    assert not is_invalid, "Invalid signature accepted"

    logger.info(
        "test_3_pass",
        test="signature_verifier",
        valid_detected=True,
        invalid_rejected=True,
    )


async def test_slack_adapter_creation():
    """Test 4: Can create SlackAdapter instance."""

    logger.info("test_4_start", test="slack_adapter_creation")

    adapter = SlackAdapter(signing_secret="test-secret")

    assert adapter is not None, "Adapter not created"
    assert adapter.signing_secret == "test-secret", "Signing secret not stored"
    assert adapter.bot_token is None, "Bot token should be None"
    assert adapter.bot_id is None, "Bot ID should be None"

    logger.info(
        "test_4_pass",
        test="slack_adapter_creation",
        has_verifier=True,
    )


async def test_event_parsing():
    """Test 5: Can parse Events API payloads."""

    logger.info("test_5_start", test="event_parsing")

    # User message payload
    user_payload = {
        "token": "token-123",
        "team_id": "T12345678",
        "api_app_id": "A12345678",
        "event": {
            "type": "message",
            "user": "U12345678",
            "text": "Hello from Slack!",
            "ts": "1234567890.123456",
            "channel": "C12345678",
            "channel_type": "channel",
        },
        "type": "event_callback",
        "event_id": "Ev12345678",
        "event_time": 1234567890,
    }

    message = SlackAdapter.parse_event(user_payload)

    assert message is not None, "Failed to parse user message"
    assert message.message_ts == "1234567890.123456", "Message TS mismatch"
    assert message.channel_id == "C12345678", "Channel ID mismatch"
    assert message.team_id == "T12345678", "Team ID mismatch"
    assert message.user_id == "U12345678", "User ID mismatch"
    assert message.text == "Hello from Slack!", "Text mismatch"
    assert not message.is_bot_message, "User message incorrectly flagged as bot"

    # Bot message payload
    bot_payload = {
        "token": "token-123",
        "team_id": "T12345678",
        "api_app_id": "A12345678",
        "event": {
            "type": "message",
            "subtype": "bot_message",
            "bot_id": "B12345678",
            "text": "Bot message",
            "ts": "1234567890.123457",
            "channel": "C12345678",
            "channel_type": "channel",
        },
        "type": "event_callback",
        "event_id": "Ev87654321",
        "event_time": 1234567891,
    }

    bot_message = SlackAdapter.parse_event(bot_payload)

    assert bot_message is not None, "Failed to parse bot message"
    assert bot_message.bot_id == "B12345678", "Bot ID mismatch"
    assert bot_message.is_bot_message, "Bot message not flagged as bot"

    # Threaded reply payload
    thread_payload = {
        "token": "token-123",
        "team_id": "T12345678",
        "api_app_id": "A12345678",
        "event": {
            "type": "message",
            "user": "U87654321",
            "text": "Thread reply",
            "ts": "1234567890.123500",
            "thread_ts": "1234567890.123456",
            "parent_user_id": "U12345678",
            "channel": "C12345678",
            "channel_type": "channel",
        },
        "type": "event_callback",
        "event_id": "Ev11111111",
        "event_time": 1234567892,
    }

    thread_message = SlackAdapter.parse_event(thread_payload)

    assert thread_message is not None, "Failed to parse thread message"
    assert thread_message.thread_ts == "1234567890.123456", "Thread TS mismatch"
    assert thread_message.is_threaded, "Thread message not flagged as threaded"

    logger.info(
        "test_5_pass",
        test="event_parsing",
        user_message_parsed=True,
        bot_message_parsed=True,
        thread_message_parsed=True,
    )


async def test_loop_prevention():
    """Test 6: Loop prevention detects bot messages."""

    logger.info("test_6_start", test="loop_prevention")

    adapter = SlackAdapter(
        signing_secret="test-secret",
        bot_id="B12345678",           # App's bot ID
        bot_user_id="U99999999",      # App's bot_user_id
    )

    # User message (should pass)
    user_message = SlackMessage(
        message_ts="1234567890.111111",
        channel_id="C12345678",
        team_id="T12345678",
        user_id="U12345678",
        bot_id=None,
        text="User message",
        thread_ts=None,
        channel_type="channel",
    )

    is_bot = adapter.is_bot_message(user_message)
    assert not is_bot, "User message incorrectly flagged as bot"

    # Bot message (should be blocked)
    bot_message = SlackMessage(
        message_ts="1234567890.222222",
        channel_id="C12345678",
        team_id="T12345678",
        user_id=None,
        bot_id="B12345678",
        text="Bot message",
        thread_ts=None,
        channel_type="channel",
    )

    is_bot = adapter.is_bot_message(bot_message)
    assert is_bot, "Bot message not detected"

    # App-as-user message (should be blocked)
    app_as_user_message = SlackMessage(
        message_ts="1234567890.333333",
        channel_id="C12345678",
        team_id="T12345678",
        user_id="U99999999",
        bot_id=None,
        text="App-as-user message",
        thread_ts=None,
        channel_type="channel",
    )

    is_bot = adapter.is_bot_message(app_as_user_message)
    assert is_bot, "App-as-user message not detected"

    # External bot message (should pass)
    external_bot_message = SlackMessage(
        message_ts="1234567890.444444",
        channel_id="C12345678",
        team_id="T12345678",
        user_id=None,
        bot_id="B87654321",  # Different bot ID
        text="External bot message",
        thread_ts=None,
        channel_type="channel",
    )

    is_bot = adapter.is_bot_message(external_bot_message)
    assert not is_bot, "External bot message incorrectly flagged as self"

    logger.info(
        "test_6_pass",
        test="loop_prevention",
        user_message_passed=True,
        self_bot_detected=True,
        app_as_user_detected=True,
        external_bot_passed=True,
    )


async def test_rendered_message():
    """Test 7: RenderedSlackMessage construction."""

    logger.info("test_7_start", test="rendered_message")

    # Simple message
    simple = RenderedSlackMessage(
        text="Jane Miller via Teams\njane@devhouse.example\n\nHello from Teams!",
        channel_id="C12345678",
        thread_ts=None,
    )

    assert not simple.is_reply, "Simple message incorrectly flagged as reply"
    assert "via Teams" in simple.text, "Attribution missing"
    assert "@" in simple.text, "Email missing"

    # Threaded reply
    reply = RenderedSlackMessage(
        text="Reply via Teams",
        channel_id="C12345678",
        thread_ts="1234567890.123456",
    )

    assert reply.is_reply, "Reply not flagged as threaded"
    assert reply.thread_ts == "1234567890.123456", "Thread TS mismatch"

    logger.info(
        "test_7_pass",
        test="rendered_message",
        simple_message_ok=True,
        reply_message_ok=True,
    )


async def test_channel_types():
    """Test 8: Channel type handling."""

    logger.info("test_8_start", test="channel_types")

    assert from_slack_channel_type("channel") == "channel", "Public channel type mismatch"
    assert from_slack_channel_type("group") == "group", "Private channel type mismatch"
    assert from_slack_channel_type("im") == "im", "DM type mismatch"
    assert from_slack_channel_type("mpim") == "mpim", "Multi-person DM type mismatch"
    assert from_slack_channel_type("unknown") == "channel", "Unknown type should default to channel"

    logger.info(
        "test_8_pass",
        test="channel_types",
        all_types_ok=True,
    )


async def test_oauth_result_model():
    """Test 9: OAuthResult data model."""

    logger.info("test_9_start", test="oauth_result_model")

    result = OAuthResult(
        bot_token="xoxb-test-token",
        team_id="T12345678",
        team_name="Test Team",
        bot_user_id="U12345678",
        user_id="U87654321",
    )

    assert result.bot_token.startswith("xoxb-"), "Bot token should start with xoxb-"
    assert result.team_id == "T12345678", "Team ID mismatch"
    assert result.team_name == "Test Team", "Team name mismatch"
    assert result.bot_user_id == "U12345678", "Bot user ID mismatch"

    logger.info(
        "test_9_pass",
        test="oauth_result_model",
        bot_token_prefix=result.bot_token[:8],
        team_id=result.team_id,
    )


async def test_non_message_events():
    """Test 10: Non-message events return None."""

    logger.info("test_10_start", test="non_message_events")

    # URL verification (returns None - handled separately)
    url_verification = {"type": "url_verification", "challenge": "test"}
    assert SlackAdapter.parse_event(url_verification) is None, "URL verification should return None"

    # Non-message event type
    team_join = {
        "token": "token-123",
        "team_id": "T12345678",
        "api_app_id": "A12345678",
        "event": {
            "type": "team_join",
            "user": "U12345678",
        },
        "type": "event_callback",
        "event_id": "Ev12345678",
        "event_time": 1234567890,
    }
    assert SlackAdapter.parse_event(team_join) is None, "Non-message event should return None"

    logger.info(
        "test_10_pass",
        test="non_message_events",
        url_verification_handled=True,
        non_message_handled=True,
    )


async def main():
    """Run all smoke tests."""

    logger.info("smoke_test_start", spike="story_-1.5_slack_sdk_python")

    tests = [
        test_slack_sdk_imports(),
        test_config_structure(),
        test_signature_verifier(),
        test_slack_adapter_creation(),
        test_event_parsing(),
        test_loop_prevention(),
        test_rendered_message(),
        test_channel_types(),
        test_oauth_result_model(),
        test_non_message_events(),
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            await test
            passed += 1
        except Exception:
            logger.exception("test_error", test=test.__name__)
            failed += 1

    logger.info(
        "smoke_test_complete",
        spike="story_-1.5_slack_sdk_python",
        passed=passed,
        failed=failed,
        total=len(tests),
    )

    if failed > 0:
        logger.error("smoke_test_failed", failed_count=failed)
        sys.exit(1)
    else:
        logger.info("smoke_test_succeeded", all_tests_passed=True)


if __name__ == "__main__":
    asyncio.run(main())

