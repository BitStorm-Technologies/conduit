# Teams SDK Python — Evaluation & Implementation Plan

**Date:** May 10, 2026
**Status:** ✅ **VALIDATED** — Teams SDK Python is recommended for Conduit

---

## Executive Summary

The **Microsoft Teams SDK for Python** (`microsoft-teams-apps`) has been validated as the correct replacement for the deprecated Bot Framework SDK.

### Key Findings

| Aspect | Status |
|--------|--------|
| SDK Status | ✅ Generally Available |
| Maintenance | ✅ Active Microsoft support |
| Python Support | ✅ Python 3.12+ (matches our requirement) |
| FastAPI Integration | ✅ Built-in FastAPIAdapter |
| Message Receipt | ✅ `@app.on_message` decorator |
| Message Posting | ✅ `ctx.send()` and `ctx.reply()` |
| JWT Verification | ✅ Automatic via app framework |
| Loop Prevention | ✅ Access to `ctx.activity.from_` |
| Concurrency | ✅ Async/await throughout |
| Documentation Quality | ✅ Excellent |

---

## SDK Overview

### Official Information

- **Repo:** https://github.com/microsoft/teams.py
- **Docs:** https://microsoft.github.io/teams-sdk/python/
- **Status:** Generally Available (as noted in README)
- **Python Version:** >=3.12 (matches our requirement)

### Core Packages

```bash
# Main packages
microsoft-teams-apps      # App framework, routing, auth
microsoft-teams-api       # API clients, activity models
microsoft-teams-botbuilder # Legacy Bot Framework compatibility
microsoft-teams-cards     # Adaptive Cards (optional)
microsoft-teams-common    # Common utilities
microsoft-teams-graph     # Microsoft Graph integration (optional)
```

### Installation

```bash
# Using uv (recommended)
uv add microsoft-teams-apps microsoft-teams-api

# Or with pip
pip install microsoft-teams-apps microsoft-teams-api

# Optional: Graph integration for advanced features
uv add "microsoft-teams-apps[graph]"
```

---

## API Usage for Conduit

### Basic Structure

```python
from microsoft_teams.apps import App, ActivityContext, FastAPIAdapter
from microsoft_teams.api import MessageActivity
from fastapi import FastAPI

# Create FastAPI app (Conduit's main app)
fastapi_app = FastAPI()

# Create Teams app with FastAPI adapter
teams_app = App(
    client_id=os.getenv("TEAMS_APP_ID"),
    client_secret=os.getenv("TEAMS_APP_SECRET"),
    tenant_id=os.getenv("TEAMS_TENANT_ID"),
    http_server_adapter=FastAPIAdapter(fastapi_app),
    messaging_endpoint="/api/webhooks/teams"  # Our webhook path
)

@teams_app.on_message
async def handle_message(ctx: ActivityContext[MessageActivity]):
    """Handle incoming Teams messages."""
    # Parse message
    teams_message = parse_teams_message(ctx.activity)

    # Check for loop (our own message)
    if is_our_message(ctx.activity):
        return

    # Send to Slack adapter
    await slack_adapter.send_to_slack(teams_message)

    # Acknowledge
    await ctx.reply("Message forwarded")
```

### Message Models

```python
from microsoft_teams.api import (
    MessageActivity,
    Activity,
    ChannelAccount,
    ConversationAccount,
)

# Incoming message data structure
ctx.activity.id              # Activity ID (use for deduplication)
ctx.activity.text            # Message text
ctx.activity.from_           # ChannelAccount (sender info)
ctx.activity.conversation    # ConversationAccount
ctx.activity.channel_data    # Teams-specific metadata
ctx.activity.recipient       # Our bot's account

# Sender info
ctx.activity.from_.id        # User ID
ctx.activity.from_.name      # Display name
ctx.activity.from_.aad_object_id  # Azure AD object ID (canonical user ID)
```

### Posting Messages

```python
# Send a message (new thread)
await ctx.send("Hello from Slack!")

# Reply to existing message
await ctx.reply("Thanks!")

# Send typed activity
from microsoft_teams.api.activities.typing import TypingActivityInput
await ctx.send(TypingActivityInput())

# Send with structured data
from microsoft_teams.api import MessageActivityInput
activity = MessageActivityInput(
    text="Hello",
    summary="Message summary"
)
await ctx.send(activity)
```

### Loop Prevention

```python
@teams_app.on_message
async def handle_message(ctx: ActivityContext[MessageActivity]):
    # Check if message is from our bot
    if ctx.activity.recipient.id == ctx.activity.from_.id:
        return  # Loop detected, ignore

    # Alternative: Check our own bot ID
    our_bot_id = get_bot_from_config()
    if ctx.activity.from_.id == our_bot_id:
        return

    # Process message
    ...
```

---

## FastAPI Integration

### Integration with Conduit's Existing FastAPI App

```python
# src/bridge/main.py
from fastapi import FastAPI
from microsoft_teams.apps import App, FastAPIAdapter, ActivityContext
from microsoft_teams.api import MessageActivity

# Create Conduit's FastAPI app
app = FastAPI()

# Create Teams app (shares same FastAPI instance)
teams_app = App(
    client_id=secrets.teams_app_id,
    client_secret=secrets.teams_app_secret,
    tenant_id=secrets.teams_tenant_id,
    http_server_adapter=FastAPIAdapter(app),
    messaging_endpoint="/api/webhooks/teams"
)

# Register Teams message handlers
@teams_app.on_message
async def handle_teams_message(ctx: ActivityContext[MessageActivity]):
    # Parse message
    teams_msg = parse_teams_message(ctx.activity)

    # Forward to Slack
    await post_to_slack(teams_msg)

# Register other routes
@app.post("/api/webhooks/slack")
async def handle_slack_webhook(request: Request):
    ...

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Start server (conduit will handle startup)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### Important: App Initialization

**Critical Detail:** The Teams SDK's `FastAPIAdapter` expects to **own the application startup**. The `teams_app.server.adapter.start(port)` method starts the uvicorn server.

For Conduit, we have two options:

#### Option 1: Teams SDK Owns Server Start (Recommended)

```python
# src/bridge/main.py
from fastapi import FastAPI
from microsoft_teams.apps import App, FastAPIAdapter

# Create FastAPI app
app = FastAPI()

# Add other routes
@app.get("/health")
async def health():
    return {"ok": True}

# Create Teams app
teams_app = App(
    http_server_adapter=FastAPIAdapter(app),
    ...
)

# Start via Teams SDK (this runs uvicorn)
if __name__ == "__main__":
    asyncio.run(teams_app.start(port=8000))
```

#### Option 2: Separate Startup (Advanced)

If we need more control, we can initialize the Teams app without it starting the server:

```python
# Initialize Teams app
teams_app = App(...)

# Register routes first
teams_app._initialized = False  # Skip auto-initialization

# Start Teams app initialization (HTTP routes)
if not teams_app._initialized:
    await teams_app.initialize()

# Start uvicorn ourselves
import uvicorn
uvicorn.run(app, host="0.0.0.0", port=8000)
```

**Recommendation:** Use Option 1 for simplicity. The Teams SDK handles all startup coordination.

---

## Comparison with Bot Framework

| Feature | Bot Framework v4 | Teams SDK Python |
|---------|------------------|------------------|
| Status | ❌ Deprecated (Dec 2025) | ✅ Generally Available |
| Support | ❌ No support tickets | ✅ Microsoft-supported |
| Message Receipt | ✅ ActivityHandler | ✅ `@app.on_message` |
| Message Posting | ✅ ConnectorClient | ✅ `ctx.send()` / `ctx.reply()` |
| JWT Verification | ✅ CloudAdapter | ✅ Built-in |
| Loop Prevention | ✅ Bot ID comparison | ✅ Bot ID comparison |
| FastAPI Integration | ⚠️ Manual (aiohttp → FastAPI bridge) | ✅ Built-in FastAPIAdapter |
| Concurrency | ✅ Async | ✅ Async |
| Type Safety | ⚠️ Partial | ✅ Pydantic models throughout |
| Future-Proof | ❌ Dead end | ✅ Strategic direction |

---

## Implementation Plan

### Phase 1: Replace Bot Framework with Teams SDK (2 days)

**Day 1: Setup & Validation**
1. [ ] Install Teams SDK Python packages
2. [ ] Update `pyproject.toml`: remove `botbuilder-*`, add `microsoft-teams-apps`, `microsoft-teams-api`
3. [ ] Create prototype Teams adapter using Teams SDK
4. [ ] Smoke test with FastAPI integration
5. [ ] Validate message receipt and posting

**Day 2: Integration & Testing**
1. [ ] Integrate with existing Conduit FastAPI app
2. [ ] Update webhook routes to use FastAPIAdapter
3. [ ] Implement loop prevention using `ctx.activity.from_`
4. [ ] Run smoke tests (similar to Bot Framework tests)
5. [ ] Update documentation

### Phase 2: Update Deliverables
1. [ ] Update `docs/spikes/teams-sdk-comparison.md` — Mark Bot Framework as deprecated
2. [ ] Update `docs/spikes/story_-1.4-summary.md` — Reflect Teams SDK decision
3. [ ] Update `docs/architecture/ADR-003.md` to v0.3 with Teams SDK recommendation
4. [ ] Update `CHANGELOG.md` with course correction note

---

## Data Structures

### Teams Message Normalization (Updated for Teams SDK)

```python
from dataclasses import dataclass
from datetime import datetime
from microsoft_teams.api import MessageActivity

@dataclass
class TeamsMessage:
    """Normalized Teams message for Conduit."""

    # Canonical IDs
    activity_id: str  # ctx.activity.id
    conversation_id: str  # ctx.activity.conversation.id
    channel_id: str  # ctx.activity.channel_id

    # Content
    text: str  # ctx.activity.text
    attachments: list  # ctx.activity.attachments

    # Sender
    sender_id: str  # ctx.activity.from_.aad_object_id or ctx.activity.from_.id
    sender_name: str  # ctx.activity.from_.name

    # Timestamp
    timestamp: datetime  # ctx.activity.timestamp

    # Raw activity
    raw_activity: MessageActivity

def parse_teams_message(activity: MessageActivity) -> TeamsMessage:
    """Parse Teams SDK Activity into normalized message."""
    return TeamsMessage(
        activity_id=activity.id,
        conversation_id=activity.conversation.id,
        channel_id=activity.channel_id,
        text=activity.text or "",
        attachments=activity.attachments or [],
        sender_id=activity.from_.aad_object_id or activity.from_.id,
        sender_name=activity.from_.name or "Unknown",
        timestamp=activity.timestamp or datetime.utcnow(),
        raw_activity=activity,
    )
```

---

## Message Posting to Teams (Updated)

### Using Teams SDK

```python
from microsoft_teams.app import ActivityContext
from microsoft_teams.api import MessageActivityInput

class TeamsAdapter:
    async def post_message(
        self,
        conversation_id: str,
        message: str,
        service_url: str,
    ) -> str:
        """
        Post a message to a Teams conversation.

        Args:
            conversation_id: Teams conversation ID
            message: Message text
            service_url: Teams service URL for the conversation

        Returns:
            Activity ID of the posted message
        """
        # Create message activity
        activity = MessageActivityInput(
            text=message,
            conversation={"id": conversation_id},
            channel_data={
                "serviceUrl": service_url,
                "tenant": {"id": self.tenant_id}
            }
        )

        # Post via context (uses SDK's authenticated client)
        response = await self.context.send(activity)

        return response.id
```

**Note:** The Teams SDK abstracts HTTP posting. We don't need direct `httpx` calls anymore. The SDK handles authentication and retries.

---

## JWT Verification

### Automatic via SDK

The Teams SDK handles JWT verification automatically. We don't need to implement custom JWT verification logic.

```python
teams_app = App(
    client_id=os.getenv("TEAMS_APP_ID"),
    client_secret=os.getenv("TEAMS_APP_SECRET"),
    tenant_id=os.getenv("TEAMS_TENANT_ID"),
    # skip_auth=False (default) -> JWT verification enabled
)
```

Authentication flow:
1. Teams POSTs to `/api/webhooks/teams` with JWT token
2. FastAPIAdapter receives the request
3. SDK validates JWT signature and claims
4. Only requests from Microsoft Teams pass through
5. Invalid or missing JWT causes 401 Unauthorized

---

## Open Questions

### To Validate in Implementation

1. **Activity ID Durability:** Do `activity.id` values change over time?
   - Expected: Stable throughout message lifecycle
   - Validate: Create message, retrieve same message, compare IDs

2. **Service URL Rotation:** Does `serviceUrl` change over time?
   - Expected: May change (Bot Framework had this issue)
   - Validate: Monitor serviceUrl across multiple messages

3. **RSC Support:** Does Teams SDK support Resource-Specific Consent?
   - Look for examples in docs or repo
   - May need to test with actual Teams tenant

4. **Message Edit/Delete Events:** Are these available in Teams SDK?
   - Check for `@app.on_message_edit`, `@app.on_message_delete` decorators
   - Fallback: Use Graph API for these events

---

## Risks & Mitigation

### Risk 1: New SDK Learning Curve
- **Impact:** Medium — API is different from Bot Framework
- **Mitigation:** Use existing examples (echo, stream) as patterns
- **Timeline:** 2 days for prototyping

### Risk 2: FastAPI Integration Complexity
- **Impact:** Low — FastAPIAdapter is well-designed
- **Mitigation:** Follow documentation; use teams_app.start() to handle startup
- **Timeline:** 1 day

### Risk 3: Missing Features
- **Impact:** Low — Teams SDK is more capable than Bot Framework
- **Mitigation:** Use Graph API or direct HTTP calls for edge cases
- **Timeline:** Document gaps, plan for v1.x

### Risk 4: Breaking Changes in Beta
- **Impact:** Low — SDK is Generally Available, not beta
- **Mitigation:** Pin to specific version in pyproject.toml
- **Timeline:** Monitor for updates

---

## Decision

### ✅ APPROVE: Teams SDK Python for Conduit

**Rationale:**
1. Bot Framework is deprecated and unmaintained
2. Teams SDK Python is Generally Available and supported
3. Provides FastAPI integration out of the box
4. Better type safety and developer experience
5. Strategic direction within Microsoft ecosystem

**Next Steps:**
1. Begin Phase 1 implementation (2 days)
2. Update all documentation
3. Proceed to Story -1.5 (Slack SDK spike) in parallel

---

**Document End**