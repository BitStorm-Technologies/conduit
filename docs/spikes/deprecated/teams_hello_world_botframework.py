"""Smoke test for Teams SDK validation (Story -1.4).

This script validates that the Bot Framework approach works:
1. Can create a BotFrameworkAdapter with JWT verification
2. Can parse a Teams Activity
3. Can construct an outbound message

Requires actual Teams credentials in secrets.dev.yaml.
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

import structlog
from botbuilder.schema import Activity

from bridge.config import get_settings
from bridge.secrets import get_secrets
from bridge.teams_adapter import RenderedTeamsMessage, TeamsAdapter

structlog.configure(processors=[structlog.processors.JSONRenderer()])
logger = structlog.get_logger(__name__)


async def test_teams_hardware_setup():
    """Test 1: Verify configuration structure is present."""

    logger.info("test_1_start", test="teams_hardware_setup")

    settings = get_settings()

    # Verify config structure (actual credentials may be placeholder values)
    assert hasattr(settings, 'teams'), "Teams config missing"
    assert hasattr(settings.teams, 'app_id'), "app_id config missing"
    assert hasattr(settings.teams, 'app_password'), "app_password config missing"
    assert hasattr(settings.teams, 'tenant_id'), "tenant_id config missing"

    # Verify secrets structure (handle missing file gracefully)
    try:
        secrets = get_secrets()
        teams_secrets = secrets.get_all_secrets().teams
        assert teams_secrets.app_id is not None, "Teams app_id missing from secrets"
        assert teams_secrets.app_password is not None, "Teams app_password missing from secrets"
        assert teams_secrets.tenant_id is not None, "Teams tenant_id missing from secrets"
        secrets_valid = True
    except FileNotFoundError:
        # Secrets file may not exist in smoke test environment
        secrets_valid = False
        logger.info(
            "test_1_skip_secrets_check",
            reason="secrets file not found (OK for spike)",
        )

    logger.info(
        "test_1_pass",
        test="teams_hardware_setup",
        config_valid=True,
        secrets_validated=secrets_valid if 'secrets_valid' in locals() else False,
    )


async def test_adapter_creation():
    """Test 2: Can create TeamsAdapter (placeholder credentials OK for spike)."""

    logger.info("test_2_start", test="adapter_creation")

    try:
        adapter = TeamsAdapter()

        assert adapter.auth.app_id is not None, "Adapter app_id not set"
        assert adapter.auth.credentials is not None, "Adapter credentials not created"
        assert adapter.auth.cloud_adapter is not None, "Cloud adapter not created"
        assert adapter.handler is not None, "Adapter handler not created"

        logger.info(
            "test_2_pass",
            test="adapter_creation",
            has_credentials=bool(adapter.auth.credentials),
        )
    except Exception as e:
        logger.error("test_2_fail", test="adapter_creation", error=str(e))
        raise


async def test_activity_parsing():
    """Test 3: Can parse a Teams Activity from JSON."""

    logger.info("test_3_start", test="activity_parsing")

    # Sample Teams message activity (simplified)
    sample_activity = {
        "type": "message",
        "id": "12345678:example-activity-id",
        "timestamp": "2026-05-10T14:30:00Z",
        "channelId": "msteams",
        "from": {
            "id": "29:1AbCdEfGhIjKlMnOpQrStUvWxYz",
            "name": "Jane Miller",
            "aadObjectId": "aaaa-bbbb-cccc-dddd-eeee",
        },
        "conversation": {
            "id": "19:conversation-id@thread.tacv2",
            "name": "General",
            "conversationType": "channel",
        },
        "text": "Hello from Conduit smoke test!",
        "channelData": {
            "teamsChannelId": "19:channel-id@thread.tacv2",
            "teamsTeamId": "19:team-id@thread.tacv2",
            "tenant": {"id": "tenant-guid-here"},
        },
        "entities": [],
        "attachments": [],
    }

    try:
        from botbuilder.schema import Activity

        activity = Activity().deserialize(sample_activity)

        assert activity.type == "message", f"Wrong type: {activity.type}"
        assert activity.id, "Activity ID missing"
        assert activity.from_property, "From property missing"
        assert activity.from_property.name == "Jane Miller", "Name mismatch"
        assert activity.text == "Hello from Conduit smoke test!", "Text mismatch"

        logger.info(
            "test_3_pass",
            test="activity_parsing",
            activity_id=activity.id,
            from_name=activity.from_property.name,
        )
    except Exception as e:
        logger.error("test_3_fail", test="activity_parsing", error=str(e))
        raise


async def test_rendered_message_construction():
    """Test 4: Can construct RenderedTeamsMessage for outbound."""

    logger.info("test_4_start", test="rendered_message_construction")

    try:
        rendered = RenderedTeamsMessage(
            text="Jane Miller via Slack\njane@devhouse.example\n\nHello from Slack!",
            conversation_id="19:target-channel@thread.tacv2",
            reply_to_id=None,
        )

        assert rendered.text, "Text is empty"
        assert rendered.conversation_id, "conversation_id missing"
        assert "@" in rendered.text, "Email address missing from text"
        assert "via Slack" in rendered.text, "Attribution missing"

        logger.info(
            "test_4_pass",
            test="rendered_message_construction",
            text_length=len(rendered.text),
        )
    except Exception as e:
        logger.error("test_4_fail", test="rendered_message_construction", error=str(e))
        raise


async def test_loop_prevention_detection():
    """Test 5: Can detect bot self-authored messages for loop prevention."""

    logger.info("test_5_start", test="loop_prevention_detection")

    try:
        adapter = TeamsAdapter()

        # Self-authored activity (from our bot)
        self_activity = {
            "type": "message",
            "id": "self-msg-123",
            "from": {"id": adapter.auth.app_id, "name": "Conduit Bridge"},
            "text": "I posted this",
            "channelId": "msteams",
            "conversation": {"id": "19:thread"},
        }

        activity = Activity().deserialize(self_activity)
        is_bot = adapter.is_bot_message(activity)

        assert is_bot, "Failed to detect self-authored message"

        # External user activity
        external_activity = {
            "type": "message",
            "id": "external-msg-456",
            "from": {"id": "29:user-id", "name": "Jane Miller"},
            "text": "External message",
            "channelId": "msteams",
            "conversation": {"id": "19:thread"},
        }

        activity = Activity().deserialize(external_activity)
        is_bot = adapter.is_bot_message(activity)

        assert not is_bot, "Incorrectly identified external message as bot message"

        logger.info("test_5_pass", test="loop_prevention_detection")
    except Exception as e:
        logger.error("test_5_fail", test="loop_prevention_detection", error=str(e))
        raise


async def test_jwt_verifier_setup():
    """Test 6: JWT verification components are properly configured."""

    logger.info("test_6_start", test="jwt_verifier_setup")

    try:
        adapter = TeamsAdapter()

        # Check credential provider
        assert adapter.auth.credential_provider is not None, "CredentialProvider not set"

        # Check authentication configuration
        assert adapter.auth.auth_config is not None, "AuthenticationConfig not set"

        # Check Bot Framework CloudAdapter
        assert adapter.auth.cloud_adapter is not None, "CloudAdapter not created"

        logger.info(
            "test_6_pass",
            test="jwt_verifier_setup",
            credential_provider_type=str(type(adapter.auth.credential_provider).__name__),
            has_cloud_adapter=True,
        )
    except Exception as e:
        logger.error("test_6_fail", test="jwt_verifier_setup", error=str(e))
        raise


async def main():
    """Run all smoke tests."""

    logger.info("smoke_test_start", spike="story_-1.4_teams_sdk")

    tests = [
        test_teams_hardware_setup(),
        test_adapter_creation(),
        test_activity_parsing(),
        test_rendered_message_construction(),
        test_loop_prevention_detection(),
        test_jwt_verifier_setup(),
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
        spike="story_-1.4_teams_sdk",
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
