"""Smoke test for Teams SDK validation (Story -1.4B).

This script validates that the Teams SDK Python approach works:
1. Teams SDK packages installed and importable
2. Can create App with FastAPIAdapter
3. Can parse a Teams Activity into normalized message
4. Can construct outbound messages
5. Loop prevention detection works
6. Integration with FastAPI works

This replaces the Bot Framework smoke tests (teams_hello_world.py).
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

import structlog
from fastapi import FastAPI
from microsoft_teams.api import MessageActivity

from bridge.config import get_settings
from bridge.teams_adapter import RenderedTeamsMessage, TeamsAdapterV2, TeamsMessage

structlog.configure(processors=[structlog.processors.JSONRenderer()])
logger = structlog.get_logger(__name__)


async def test_teams_sdk_imports():
    """Test 1: Verify Teams SDK packages can be imported."""

    logger.info("test_1_start", test="teams_sdk_imports")

    try:
        from microsoft_teams.apps import App, FastAPIAdapter, ActivityContext
        from microsoft_teams.api import MessageActivity

        logger.info(
            "test_1_pass",
            test="teams_sdk_imports",
            imports=["App", "FastAPIAdapter", "ActivityContext", "MessageActivity"],
        )
    except ImportError as e:
        logger.error("test_1_fail", test="teams_sdk_imports", error=str(e))
        raise


async def test_config_structure():
    """Test 2: Verify configuration structure is present."""

    logger.info("test_2_start", test="config_structure")

    settings = get_settings()

    assert hasattr(settings, "teams"), "Teams config missing"
    assert hasattr(settings.teams, "app_id"), "app_id config missing"
    assert hasattr(settings.teams, "app_password"), "app_password config missing"
    assert hasattr(settings.teams, "tenant_id"), "tenant_id config missing"

    logger.info(
        "test_2_pass",
        test="config_structure",
        has_app_id=bool(settings.teams.app_id),
        has_app_password=bool(settings.teams.app_password),
        has_tenant_id=bool(settings.teams.tenant_id),
    )


async def test_fastapi_adapter_creation():
    """Test 3: Can create FastAPIAdapter wrapper."""

    logger.info("test_3_start", test="fastapi_adapter_creation")

    try:
        from microsoft_teams.apps import App, FastAPIAdapter
        from fastapi import FastAPI

        # Create FastAPI app
        app = FastAPI()

        # Create adapter
        adapter = FastAPIAdapter(app=app)

        assert adapter is not None, "Adapter not created"
        assert adapter.app is app, "Adapter does not wrap app"

        logger.info(
            "test_3_pass",
            test="fastapi_adapter_creation",
            adapter_type=str(type(adapter).__name__),
        )
    except Exception as e:
        logger.error("test_3_fail", test="fastapi_adapter_creation", error=str(e))
        raise


async def test_teams_app_creation():
    """Test 4: Can create Teams SDK App instance."""

    logger.info("test_4_start", test="teams_app_creation")

    try:
        from microsoft_teams.apps import App, FastAPIAdapter
        from fastapi import FastAPI

        app = FastAPI()
        adapter = FastAPIAdapter(app=app)

        # Create Teams App
        teams_app = App(
            client_id="test-app-id",
            client_secret="test-secret",
            tenant_id="test-tenant",
            http_server_adapter=adapter,
            messaging_endpoint="/api/webhooks/teams",
        )

        assert teams_app is not None, "Teams app not created"

        logger.info(
            "test_4_pass",
            test="teams_app_creation",
            app_type=str(type(teams_app).__name__),
        )
    except Exception as e:
        logger.error("test_4_fail", test="teams_app_creation", error=str(e))
        raise


async def test_activity_parsing():
    """Test 5: Can parse a Teams Activity into normalized message."""

    logger.info("test_5_start", test="activity_parsing")

    try:
        # Create a mock MessageActivity
        # Note: Teams SDK MessageActivity is Pydantic-based
        from microsoft_teams.api import (
            MessageActivity,
            Account,
            ConversationAccount,
        )

        activity = MessageActivity(
            id="12345678:example-activity-id",
            channel_id="msteams",
            text="Hello from Teams SDK smoke test!",
            from_=Account(
                id="29:1AbCdEfGhIjKlMnOpQrStUvWxYz",
                name="Jane Miller",
                aad_object_id="aaaa-bbbb-cccc-dddd-eeee",
            ),
            recipient=Account(id="bot-123", name="Conduit Bridge"),
            conversation=ConversationAccount(
                id="19:conversation-id@thread.tacv2",
                name="General",
                conversation_type="groupChat",
            ),
        )

        # Normalize the message
        normalized = TeamsMessage.from_activity(activity)

        assert normalized.activity_id == "12345678:example-activity-id", "Activity ID mismatch"
        assert normalized.text == "Hello from Teams SDK smoke test!", "Text mismatch"
        assert normalized.sender_name == "Jane Miller", "Sender name mismatch"
        assert normalized.sender_id == "aaaa-bbbb-cccc-dddd-eeee", "Sender ID mismatch"
        assert normalized.conversation_id == "19:conversation-id@thread.tacv2", "Conversation ID mismatch"

        logger.info(
            "test_5_pass",
            test="activity_parsing",
            activity_id=normalized.activity_id,
            sender_name=normalized.sender_name,
            text_length=len(normalized.text),
        )
    except Exception as e:
        logger.error("test_5_fail", test="activity_parsing", error=str(e))
        raise


async def test_rendered_message_construction():
    """Test 6: Can construct RenderedTeamsMessage for outbound."""

    logger.info("test_6_start", test="rendered_message_construction")

    try:
        rendered = RenderedTeamsMessage(
            text="Jane Miller via Slack\njane@devhouse.example\n\nHello from Slack!",
            conversation_id="19:target-channel@thread.tacv2",
            reply_to_id=None,
            is_reply=False,
        )

        assert rendered.text, "Text is empty"
        assert rendered.conversation_id, "conversation_id missing"
        assert "@" in rendered.text, "Email address missing from text"
        assert "via Slack" in rendered.text, "Attribution missing"
        assert not rendered.is_reply, "Should not be flagged as reply"

        logger.info(
            "test_6_pass",
            test="rendered_message_construction",
            text_length=len(rendered.text),
            is_reply=rendered.is_reply,
        )
    except Exception as e:
        logger.error("test_6_fail", test="rendered_message_construction", error=str(e))
        raise


async def test_teams_adapter_creation():
    """Test 7: Can create TeamsAdapterV2 instance."""

    logger.info("test_7_start", test="teams_adapter_creation")

    try:
        adapter = TeamsAdapterV2()

        assert adapter is not None, "Adapter not created"
        assert adapter.app is None, "App should not be initialized yet"
        assert adapter.message_handler is None, "Handler should be None"

        logger.info(
            "test_7_pass",
            test="teams_adapter_creation",
            adapter_type=str(type(adapter).__name__),
        )
    except Exception as e:
        logger.error("test_7_fail", test="teams_adapter_creation", error=str(e))
        raise


async def test_teams_adapter_integration():
    """Test 8: Can integrate adapter with FastAPI app."""

    logger.info("test_8_start", test="teams_adapter_integration")

    try:
        from fastapi import FastAPI

        # Create FastAPI app
        app = FastAPI()

        # Create and initialize adapter
        adapter = TeamsAdapterV2()

        # Mock message handler
        async def mock_handler(message, ctx):
            logger.info("test_handler_invoked", sender=message.sender_name)

        await adapter.initialize(app, message_handler=mock_handler)

        assert adapter.app is not None, "App not initialized"
        assert adapter.message_handler is not None, "Handler not set"
        assert adapter.app.bot_id is not None, "Bot ID not set"

        logger.info(
            "test_8_pass",
            test="teams_adapter_integration",
            bot_id=adapter.app.bot_id[:8] + "...",  # Log partial ID for safety
            has_handler=True,
        )
    except Exception as e:
        logger.error("test_8_fail", test="teams_adapter_integration", error=str(e))
        raise


async def test_loop_prevention_logic():
    """Test 9: Loop prevention detection logic."""

    logger.info("test_9_start", test="loop_prevention_logic")

    try:
        from microsoft_teams.api import (
            MessageActivity,
            Account,
            ConversationAccount,
        )

        # Create adapter
        adapter = TeamsAdapterV2()
        bot_id = "1234567890"

        # Message from bot (should be filtered)
        bot_activity = MessageActivity(
            id="bot-msg-123",
            channel_id="msteams",
            text="I posted this",
            from_=Account(id=bot_id, name="Conduit Bridge"),
            recipient=Account(id=bot_id, name="Conduit Bridge"),
            conversation=ConversationAccount(id="19:thread", conversation_type="groupChat"),
        )
        bot_normalized = TeamsMessage.from_activity(bot_activity)

        # Simulate bot ID setting (normally from config)
        adapter.app = type("obj", (object,), {"bot_id": bot_id})()

        is_bot = adapter.is_bot_message(bot_normalized)
        assert is_bot, "Failed to detect self-authored message"

        # Message from external user (should pass)
        user_activity = MessageActivity(
            id="user-msg-456",
            channel_id="msteams",
            text="External message",
            from_=Account(id="29:user-id", name="Jane Miller", aad_object_id="zzzz-yyyy-xxxx"),
            recipient=Account(id="bot-123", name="Conduit Bridge"),
            conversation=ConversationAccount(id="19:thread", conversation_type="groupChat"),
        )
        user_normalized = TeamsMessage.from_activity(user_activity)

        is_bot = adapter.is_bot_message(user_normalized)
        assert not is_bot, "Incorrectly identified external message as bot message"

        logger.info(
            "test_9_pass",
            test="loop_prevention_logic",
            bot_message_detected=True,
            user_message_passed=True,
        )
    except Exception as e:
        logger.error("test_9_fail", test="loop_prevention_logic", error=str(e))
        raise


async def main():
    """Run all smoke tests."""

    logger.info("smoke_test_start", spike="story_-1.4b_teams_sdk_python")

    tests = [
        test_teams_sdk_imports(),
        test_config_structure(),
        test_fastapi_adapter_creation(),
        test_teams_app_creation(),
        test_activity_parsing(),
        test_rendered_message_construction(),
        test_teams_adapter_creation(),
        test_teams_adapter_integration(),
        test_loop_prevention_logic(),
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
        spike="story_-1.4b_teams_sdk_python",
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