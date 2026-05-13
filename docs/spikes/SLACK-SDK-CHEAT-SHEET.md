# Slack SDK Python Cheat Sheet — For Conduit

Quick reference for common Slack SDK operations in Conduit.

---

## Installation

```bash
uv add slack-sdk
```

---

## Web Client (Async)

### Create Client

```python
from slack_sdk.web.async_client import AsyncWebClient

client = AsyncWebClient(token="xoxb-your-bot-token")
```

### Post Message

```python
response = await client.chat_postMessage(
    channel="C12345678",           # Channel ID
    text="Hello from Conduit!",    # Message text
    thread_ts="1234567890.123456", # Optional: for reply
)

if response["ok"]:
    message_ts = response["message"]["ts"]  # Returns like "1234567890.123456"
```

### Get User Info

```python
# Basic info
response = await client.users_info(user="U12345678")
user = response["user"]
name = user["name"]
real_name = user["real_name"]

# With email (requires `users:read.email`)
response = await client.users_info(user="U12345678", includes_profile=True)
email = response["user"]["profile"]["email"]
```

### List Channels (paginated)

```python
cursor = None
while True:
    response = await client.conversations_list(
        types="public_channel",  # or "private_channel" with `groups:read`
        cursor=cursor,
        limit=100,
    )
    for channel in response["channels"]:
        print(channel["id"], channel["name"])

    cursor = response.get("response_metadata", {}).get("next_cursor")
    if not cursor:
        break
```

### Auth Test (get bot ID)

```python
response = await client.auth_test()
bot_id = response["bot_id"]          # "B12345678"
bot_user_id = response["user_id"]    # "U12345678"
team_id = response["team_id"]        # "T12345678"
```

---

## Webhook Signature Verification

### Using SignatureVerifier

```python
from slack_sdk.signature import SignatureVerifier

verifier = SignatureVerifier(signing_secret="your-signing-secret")

# From FastAPI Request
is_valid = verifier.is_valid(
    body=await request.body(),           # Raw bytes!
    timestamp=request.headers.get("x-slack-request-timestamp"),
    signature=request.headers.get("x-slack-signature"),
)
```

### Manual Verification (fallback)

```python
import hmac
import hashlib
import time

def verify_signature(
    body: bytes,
    timestamp: str,
    signature: str,
    signing_secret: str,
) -> bool:
    # Check timestamp window (5 minutes)
    if abs(time.time() - int(timestamp)) > 300:
        return False

    # Compute signature
    sig_basestring = f"v0:{timestamp}:{body.decode('utf-8')}"
    expected = "v0=" + hmac.new(
        signing_secret.encode(),
        sig_basestring.encode(),
        hashlib.sha256,
    ).hexdigest()

    # Constant-time compare
    return hmac.compare_digest(expected, signature)
```

---

## Events API

### Event Payload Structure

```json
{
  "token": "verification-token",
  "team_id": "T12345678",
  "api_app_id": "A12345678",
  "event": {
    "type": "message",
    "user": "U12345678",
    "text": "Hello world",
    "ts": "1234567890.123456",
    "channel": "C12345678",
    "event_ts": "1234567890.123456",
    "channel_type": "channel"
  },
  "type": "event_callback",
  "event_id": "Ev12345678",
  "event_time": 1234567890
}
```

### URL Verification (on install)

```python
if payload.get("type") == "url_verification":
    challenge = payload.get("challenge")
    return {"challenge": challenge}
```

### Bot Message Event

```json
{
  "event": {
    "type": "message",
    "subtype": "bot_message",
    "bot_id": "B12345678",
    "text": "Bot message",
    "ts": "1234567890.123456",
    "channel": "C12345678"
  }
}
```

### Threaded Reply Event

```json
{
  "event": {
    "type": "message",
    "user": "U12345678",
    "text": "Thread reply",
    "ts": "1234567890.123456",
    "thread_ts": "1234567890.123400",  # Parent TS
    "parent_user_id": "U87654321",
    "channel": "C12345678"
  }
}
```

---

## OAuth 2.0 Flow

### Step 1: Redirect to OAuth

```python
from urllib.parse import urlencode

oauth_url = f"https://slack.com/oauth/v2/authorize?{urlencode({
    'client_id': client_id,
    'scope': 'channels:read,channels:history,chat:write,users:read,users:read.email,team:read',
    'redirect_uri': 'https://your-domain.com/slack/oauth/callback',
})}"
```

### Step 2: Exchange Code for Token

```python
from slack_sdk import WebClient

client = WebClient()
response = await client.oauth_v2_access(
    client_id=client_id,
    client_secret=client_secret,
    code=authorization_code,
    redirect_uri=redirect_uri,
)

if response["ok"]:
    bot_token = response["access_token"]
    team_id = response["team"]["id"]
    bot_user_id = response["bot_user_id"]
```

### Step 3: Get Bot ID (for loop prevention)

```python
auth_response = await client.auth_test(token=bot_token)
bot_id = auth_response["bot_id"]
```

---

## Error Handling

### SlackApiError

```python
from slack_sdk.errors import SlackApiError

try:
    response = await client.chat_postMessage(channel="C123", text="Hello")
except SlackApiError as e:
    if e.response["error"] == "not_in_channel":
        # Bot not in channel
    elif e.response["error"] == "channel_not_found":
        # Invalid channel ID
    else:
        # Other error
        print(f"Error: {e.response['error']}")
```

---

## Loop Prevention

```python
def should_relay(event: dict, self_bot_id: str, self_bot_user_id: str):
    """Check if message should be relayed (not from self)."""
    bot_id = event.get("bot_id")
    user_id = event.get("user")
    subtype = event.get("subtype")

    # Bot message (check against bot_id)
    if bot_id and bot_id == self_bot_id:
        return False

    # User message (check against bot_user_id for app-as-user)
    if user_id and user_id == self_bot_user_id:
        return False

    # Change message from bot ( edits, deleted )
    if subtype == "bot_message" and bot_id == self_bot_id:
        return False

    return True
```

---

## Testing

### Mock WebClient in Tests

```python
from unittest.mock import AsyncMock, patch

async def test_post_message():
    with patch("slack_sdk.web.async_client.AsyncWebClient.chat_postMessage") as mock_post:
        mock_post.return_value = {
            "ok": True,
            "message": {"ts": "1234567890.123456"},
        }

        success, ts = await adapter.post_message("C123", "Hello")
        assert success
        assert ts == "1234567890.123456"
```

---

## Useful Links

- Python Slack SDK Docs: https://slack.dev/python-slack-sdk/
- Events API Docs: https://api.slack.com/apis/connections/events-api
- Scopes Reference: https://api.slack.com/scopes
- API Methods: https://api.slack.com/methods