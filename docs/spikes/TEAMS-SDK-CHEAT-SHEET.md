# Teams SDK Python — Quick Reference

**For Story -1.4B Migration**

---

## Installation

```bash
# Remove old
uv remove botbuilder-core botbuilder-schema botbuilder-integration-aiohttp

# Add new
uv add microsoft-teams-apps
uv add microsoft-teams-api
```

---

## Basic Structure

```python
from fastapi import FastAPI
from microsoft_teams.apps import App, FastAPIAdapter, ActivityContext
from microsoft_teams.api import MessageActivity
import os

# FastAPI app
app = FastAPI()

# Teams app (uses FastAPIAdapter)
teams_app = App(
    client_id=os.getenv("TEAMS_APP_ID"),
    client_secret=os.getenv("TEAMS_APP_SECRET"),
    tenant_id=os.getenv("TEAMS_TENANT_ID"),
    http_server_adapter=FastAPIAdapter(app),
    messaging_endpoint="/api/webhooks/teams"
)

# Message handler
@teams_app.on_message
async def handle_message(ctx: ActivityContext[MessageActivity]):
    # Process message
    text = ctx.activity.text

    # Send back
    await ctx.reply(f"Got: {text}")

# Start server
if __name__ == "__main__":
    import asyncio
    asyncio.run(teams_app.start(port=8000))
```

---

## Activity Fields

```python
ctx.activity.id               # Activity ID (use for deduplication)
ctx.activity.text             # Message text
ctx.activity.from_.id         # Sender ID
ctx.activity.from_.name       # Sender name
ctx.activity.from_.aad_object_id  # Azure AD object ID (canonical)
ctx.activity.conversation.id  # Conversation ID
ctx.activity.channel_id       # Channel ID
ctx.activity.timestamp        # Timestamp
ctx.activity.channel_data     # Teams metadata
```

---

## Posting Messages

```python
# Reply to existing message
await ctx.reply("Thanks!")

# Send new message
await ctx.send("Hello!")

# Send typed indicator
from microsoft_teams.api.activities.typing import TypingActivityInput
await ctx.send(TypingActivityInput())
```

---

## Loop Prevention

```python
BOT_ID = os.getenv("TEAMS_BOT_ID")  # Store this in config

@teams_app.on_message
async def handle_message(ctx: ActivityContext[MessageActivity]):
    # Check if message is from our own bot
    if ctx.activity.from_.id == BOT_ID:
        return  # Skip

    # Process message
    ...
```

---

## Normalized Message

```python
from dataclasses import dataclass
from datetime import datetime
from microsoft_teams.api import MessageActivity

@dataclass
class TeamsMessage:
    activity_id: str
    conversation_id: str
    channel_id: str
    text: str
    sender_id: str
    sender_name: str
    timestamp: datetime

def parse_teams_message(activity: MessageActivity) -> TeamsMessage:
    return TeamsMessage(
        activity_id=activity.id,
        conversation_id=activity.conversation.id,
        channel_id=activity.channel_id,
        text=activity.text or "",
        sender_id=activity.from_.aad_object_id or activity.from_.id,
        sender_name=activity.from_.name or "Unknown",
        timestamp=activity.timestamp or datetime.utcnow(),
    )
```

---

## Environment Variables

```bash
# Required
TEAMS_APP_ID=...
TEAMS_APP_SECRET=...
TEAMS_TENANT_ID=...

# Optional
PORT=3978
```

---

## Common Operations

### Get sender name
```python
sender_name = ctx.activity.from_.name
```

### Check if user is signed in
```python
if ctx.is_signed_in:
    # User is authenticated
```

### Get conversation ID
```python
conv_id = ctx.activity.conversation.id
```

---

## Decorators

```python
@teams_app.on_message                        # Any message
@teams_app.on_message_pattern(re.compile(r"hello"))  # Pattern match
@teams_app.on_install                        # Bot installed
@teams_app.on_update                         # Bot updated
@teams_app.on_uninstall                      # Bot uninstalled
# Check docs for more...
```

---

## Testing (Quick Smoke Test)

```python
import asyncio
import os
from microsoft_teams.apps import App, ActivityContext
from microsoft_teams.api import MessageActivity

async def test_basic():
    app = App(
        client_id="test",
        client_secret="test",
        tenant_id="test"
    )

    @app.on_message
    async def handler(ctx):
        assert ctx.activity.text == "hello"
        print("✅ Handler works!")

    # Create mock activity
    # (Need to check how to test without full HTTP stack)

if __name__ == "__main__":
    asyncio.run(test_basic())
```

---

## Links

- **Official docs:** https://microsoft.github.io/teams-sdk/python/
- **GitHub:** https://github.com/microsoft/teams.py
- **Examples:** https://github.com/microsoft/teams.py/tree/main/examples
- **Action plan:** `docs/spikes/story_-1.4b-action-plan.md`

---

**Tips:**
1. Teams SDK handles JWT auth automatically — don't implement manually
2. FastAPIAdapter shares your FastAPI app — just pass it in
3. Use ` teams_app.start(port)` to run the server
4. Check examples in the repo for patterns

---

**Happy coding! 🚀**