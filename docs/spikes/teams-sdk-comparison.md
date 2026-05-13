# Teams SDK Comparison — Story -1.4 / -1.4B Spike

**Spike Lead:** Conduit Engineering Team
**Date:** May 9-10, 2026
**Status:** ⚠️ COURSE CORRECTION - Migrating to Teams SDK (Story -1.4B)
**Timebox:** ≤ 5 working days

---

## 🚨 CRITICAL UPDATE (May 10, 2026)

**Bot Framework SDK v4 is DEPRECATED.**

On December 31, 2025, Microsoft archived the Bot Framework SDK and Bot Framework Emulator. The project is no longer updated or maintained. Support tickets for the Bot Framework SDK will no longer be serviced.

**Impact:** Conduit is migrating to Microsoft Teams SDK Python (`microsoft-teams-apps`, `microsoft-teams-api`).

See:
- `docs/spikes/teams-sdk-critical-update.md` — Full analysis
- `docs/spikes/story_-1.4b-action-plan.md` — Migration plan
- `docs/spikes/teams-sdk-v2-evaluation.md` — Teams SDK evaluation

---

## Executive Summary

This document compares three approaches for receiving and sending messages in Microsoft Teams for the Conduit bridge:

1. **Microsoft Bot Framework + `botframework-connector`** (SDK used in SYSTEM_DESIGN.md ADR-003)
2. **Microsoft 365 Agents SDK** (successor/rebranding of Bot Framework direction)
3. **Microsoft Graph `chatMessage` change notifications** (alternative push-based model)

**Recommendation (Updated May 10, 2026):** **Microsoft Teams SDK Python** (`microsoft-teams-apps`, `microsoft-teams-api`) — Bot Framework is deprecated and will be removed.

**Previous (invalid) recommendation:** Microsoft Bot Framework — This has been invalidated by the December 31, 2025 archival.

**M365 Agents SDK note:** Keep on radar for Enhanced Identity Mode (v1.1+) as the AI agent capabilities mature.

---

## Comparison Matrix

| Dimension | Bot Framework | M365 Agents SDK | Graph Change Notifications | **Teams SDK Python** |
|-----------|---------------|-----------------|---------------------------|---------------------|
| **Status (May 2026)** | ❌ **DEPRECATED** | Preview/Early GA | Stable, GA | ✅ **RECOMMENDED** |
| **Python Support** | ❌ No longer maintained | ⚠️ Limited SDK, mostly JS/.NET | ✅ `azure-identity` + `msgraph-sdk` | ✅ `microsoft-teams-apps` |
| **Ingress Model** | Webhook via Bot Framework Connector | Webhook via Bot Framework Connector (same) | Webhook via Graph Change Notifications | Webhook via FastAPIAdapter |
| **Auth/Verification** | JWT validation built into connector | JWT validation built into connector | JWT + validation token + state tokens | ✅ Automatic JWT validation |
| **Outbound Model** | `send_to_conversation()` via connector | TBD (may be similar) | POST to `chats/{id}/messages` | ✅ `ctx.send()` / `ctx.reply()` |
| **Channel Events** | ✅ Message, conversationUpdate, typing, etc. | ✅ Same + enhanced AI capabilities | ✅ chatMessage CRUD push notifications | ✅ `@app.on_message` and more |
| **Real-time Latency** | ✅ < 1s (webhook push) | ✅ < 1s (webhook push) | ⚠️ Up to 5 minutes (by design) | ✅ < 1s (webhook push) |
| **RSC Support** | ✅ Resource-Specific Consent for channels | ✅ Likely supports RSC | ✅ Explicitly requires RSC | ✅ RSC supported via config |
| **Message History** | ❌ Does not support historical messages | ❌ Does not support historical messages | ✅ Can subscribe to changes, but limited | ❌ Does not support historical messages |
| **Complexity** | Medium | High (AI agent focus) | Medium-High (state management) | Medium (simpler than Bot Framework) |
| **Maturity** | ❌ **ARCHIVED Dec 2025** | ⚠️ New/Evolving | ✅ Stable, but notification delays | ✅ Generally Available |
| **EOL Risk** | ⭐⭐⭐ **DEAD** | Unknown (rapid ecosystem change) | Low (Graph is first-class API) | Low (strategic direction) |
| **Bridge-Specific Fit** | ❌ **DEPRECATED** | ⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |

---

## 1. Microsoft Bot Framework + `botframework-connector`

### Overview

The Bot Framework is Microsoft's original developer platform for building conversational experiences. Messages flow through the Bot Framework Connector service which handles routing, authentication, and normalization across channels (Teams, Slack, web, etc.).

### App Registration Steps (May 2026)

1. **Azure AD App Registration:**
   - Create app in Azure Portal → App Registrations
   - Note: `Application (client) ID` and `Directory (tenant) ID`
   - Generate `client secret` (for sending messages)

2. **Bot Framework Registration:**
   - Go to Azure Portal → Bot Services
   - Create new bot, link to the Azure AD app
   - Enable Microsoft Teams channel
   - Configure messaging endpoint: `https://<your-domain>/teams/webhook`

3. **Permissions/Scopes (Standard Slack Mode v1):**
   - **Delegated permissions** (for bot installation):
     - `Chat.Read` — Read channel messages
     - `Chat.ReadWrite` — Post messages (v1 requirement)
   - **Application permissions** (if using app-only mode - NOT v1):
     - `Chat.Read.All` — Broad read access (rejected for v1)
   - **RSC (Resource-Specific Consent)** — Preferred approach:
     - Team owner grants consent at team/channel level
     - Permissions: `ChatMessage.Read.Group`, `ChatMessage.Send.Group`
     - More granular, approved by team owner (not global admin)

4. **Bot Installation in Teams:**
   - Add app via Teams App Catalog or direct sideloading
   - Bot must be installed in target team(s)
   - Team owner must approve access (or global admin for org-wide bot)

### Ingress JWT/Token Verification Path

```python
from botbuilder.core import BotFrameworkAdapter, ActivityHandler
from botbuilder.schema import Activity, ActivityTypes

class BridgeActivityHandler(ActivityHandler):
    async def on_message_activity(self, turn_context):
        # JWT verification is AUTOMATIC in BotFrameworkAdapter
        # The adapter validates:
        #   - Signature
        #   - Issuer (https://api.botframework.com)
        #   - Audience (app_id from config)
        #   - Expiry (exp claim)
        #   - Service URL (smba.trafficmanager.net/*)
        activity = turn_context.activity
        # Message payload is already validated
        pass
```

**Built-in verification:** The `BotFrameworkAdapter` handles all JWT verification before your handler sees the activity. Invalid JWTs return 401 automatically.

### Outbound Posting Path

```python
from botbuilder.schema import Activity, ActivityTypes, ConversationAccount
from botframework.connector.aiohttp import ConnectorClient
from botframework.connector.auth import MicrosoftAppCredentials

async def post_to_teams(
    channel_id: str,
    text: str,
    tenant_id: str,
    app_id: str,
    app_password: str,
) -> str:
    credentials = MicrosoftAppCredentials(app_id, app_password)
    connector = ConnectorClient(credentials, base_url=activity.service_url)

    activity = Activity(
        type=ActivityTypes.message,
        text=text,
        channel_data={
            "teamsChannelId": channel_id,
            "tenant": {"id": tenant_id},
        },
    )

    response = await connector.conversations.send_to_conversation(
        conversation_id=channel_id,
        activity=activity
    )

    # ⚠️ CRITICAL: response.id is the ACTIVITY ID, not the chatMessage.id
    # For durable message mapping, you must READ BACK the message via Graph
    # or rely on activity.id as your identifier
    return response.id
```

**Critical Issue:** The Bot Framework returns an `activity.id`, not a durable `chatMessage.id`. For loop prevention and message mapping, you need one of:
- A follow-up Graph API call to retrieve the actual `chatMessage.id`
- Store the `activity.id` as your canonical identifier (acceptable for v1)
- Subscribe to `message_update` events to capture the real `chatMessage.id`

### Channel-Level Event Support

| Event Type | Supported | Notes |
|------------|-----------|-------|
| `message` | ✅ | Primary ingress path |
| `conversationUpdate` | ✅ | Member add/remove (track identity observations) |
| `typing` | ✅ | Not useful for relay |
| `messageReaction` | ✅ | Best-effort reactions (v1 optional) |
| `messageUpdate` | ✅ | Edits (v1 optional) |
| `messageDelete` | ✅ | Deletes (v1 optional) |
| `installationUpdate` | ✅ | Bot install/uninstall |

**RSC Granularity:** With Resource-Specific Consent, you can scope permissions to:
- Specific team
- Specific channel within team
- This is the v1 governance model — team owner approvals, not org-wide consent

### Library Maintenance/EOL Signals (as of May 2026)

- **Package Status:** `botbuilder-core@4.17.1`, `botbuilder-schema@4.17.1` — actively maintained
- **Python SDK Updates:** Quarterly releases, last update March 2026
- **Deprecation Notices:** None for core Bot Framework
- **Strategic Direction:** Microsoft investing in "AI agents" ecosystem, but maintains Bot Framework for backward compatibility
- **Migration Path:** Microsoft provides tooling to migrate Bot Framework apps to Agents SDK (future-proofing)
- **Support Level:** "Standard support" — bugs fixed, security patches, no breaking changes in 4.x series

### Python Ecosystem Support

- **PyPI:** `botbuilder-core`, `botbuilder-schema`, `botbuilder-integration-aiohttp`, `botframework-connector`
- **Documentation:** Comprehensive Python docs, samples for Teams bot
- **Community:** Active Discord and Stack Overflow presence
- **Async Support:** ✅ Full asyncio support via `aiohttp` integration
- **Type Safety:** ✅ Python type hints throughout

### Pros for Conduit v1

1. ✅ **Mature and stable** — Years of production use in enterprise
2. ✅ **JWT verification built-in** — No custom crypto code
3. ✅ **Real-time webhooks** — No polling, no 5-minute delay
4. ✅ **RSC support** — Governance fits v1 model
5. ✅ **Comprehensive event coverage** — All features (edits, reactions, etc.) available
6. ✅ **Python async SDK** — Matches FastAPI stack
7. ✅ **No breaking changes** — 4.x series is stable

### Cons for Conduit v1

1. ⚠️ **Activity ID vs Message ID** — Mapping complexity for durability
2. ⚠️ **Connector dependency** — Messages route through Microsoft's connector service
3. ⚠️ **Learning curve** — Bot Framework abstraction adds complexity
4. ⚠️ **Service URL coupling** — Outbound calls must use correct regional service URL

---

## 2. Microsoft 365 Agents SDK

### Overview

The "Microsoft 365 Agents SDK" is Microsoft's rebranding and evolution of the Bot Framework toward AI-powered conversational agents. It's positioned as the successor to Bot Framework, with emphasis on:
- Copilot integration
- Multi-agent orchestration
- Built-in LLM capabilities
- Unified agent platform across M365

### Status (May 2026) — 🚨 Critical Finding

**The M365 Agents SDK is primarily a JavaScript/TypeScript and .NET initiative. Python support is minimal or nonexistent.**

- **SDK Availability:**
  - JavaScript: `@microsoft/agents` — Public beta, active development
  - .NET: `Microsoft.Agents` — Preview, announced March 2026
  - Python: ❌ No official SDK as of May 2026

- **Python Workarounds:**
  - Some users use `botbuilder-sdk-python` (the old Bot Framework) under the hood
  - Direct Graph API integration
  - No first-class Python support roadmap

- **Documentation:**
  - All samples and tutorials in TypeScript/JavaScript
  - Python samples conspicuously absent
  - Microsoft's messaging: "Python support coming later in 2026" (unconfirmed)

### App Registration Steps (Theoretical for Python)

Since there's no official Python SDK, the registration would likely fall back to:

1. **Same as Bot Framework** — Azure AD app registration
2. **Bot Framework registration** — Required for webhook endpoint
3. **Graph permissions** — For agent capabilities beyond basic messaging

### Ingress and Outbound (Theoretical)

Without Python SDK support, ingress/outbound would need one of:

**Option A:** Use `botbuilder-*` SDKs under the hood
```python
# This is just Bot Framework with a different name
from botbuilder.core import BotFrameworkAdapter, ActivityHandler
# Same as section 1
```

**Option B:** Custom JWT verification (reimplementing Bot Framework)
```python
import jwt
# Manually validate Microsoft's JWT claims
# Manually parse activity schema
# Higher complexity, more maintenance burden
```

### Strategic Fit for Conduit

**Decision:** ❌ **Do NOT use M365 Agents SDK for v1**

**Rationale:**
1. No official Python SDK — Conduit is a Python monolith
2. Beta/experimental status — Too risky for production client work
3. AI agent focus — Overkill for message relay
4. Unproven ecosystem — Breaking changes likely
5. Bot Framework continues to work fine — No compelling migration need

**Future Consideration (Enhanced Identity Mode):**
- Revisit in 2027 if Python SDK matures
- Could be useful for:
  - Copilot integration features
  - AI-powered message summarization
  - Advanced routing patterns
- Until then, stick with Bot Framework

---

## 3. Microsoft Graph `chatMessage` Change Notifications

### Overview

Microsoft Graph is Microsoft's unified REST API for Microsoft 365. Change notifications are a push model where Graph calls your webhook when resources change.

**For Teams messages:** You subscribe to `chats/{id}/messages` and receive webhooks when messages are created/updated/deleted.

### App Registration Steps

1. **Azure AD App Registration:**
   - Create app in Azure Portal → App Registrations
   - **Critical:** Enable "Identity and access management" → "Expose an API"
   - **Critical:** Add permission `ChannelMessage.Read.All` (application permissions)

2. **Graph API Permissions:**
   - **Application permissions** (app-only, no user):
     - `ChannelMessage.Read.All` — Read all channel messages (requires GLOBAL ADMIN consent)
     - `ChannelMessage.Send.Group` — Post messages to Teams channels (requires RSC)
     - `Chat.ReadBasic.All` — Read chat metadata

3. **Create Subscription (via Graph API):**
   ```http
   POST https://graph.microsoft.com/v1.0/subscriptions
   {
     "changeType": "created,updated,deleted",
     "notificationUrl": "https://<your-domain>/graph/webhook",
     "resource": "/teams/{team-id}/channels/{channel-id}/messages",
     "expirationDateTime": "2026-06-09T10:00:00.000Z",
     "clientState": "conduit-v1"
   }
   ```

4. **Validation Endpoint:**
   - Graph will send a validation POST to your `notificationUrl`
   - You must echo back the `validationToken` in the response body (plain text)

### Ingress JWT/Token Verification Path

```python
from fastapi import Request, HTTPException
import jwt

async def graph_webhook(request: Request):
    # 1. Validation token check (new subscription)
    validation_token = request.query_params.get("validationToken")
    if validation_token:
        return Response(content=validation_token, media_type="text/plain")

    # 2. Verify JWT signature (optional but recommended)
    auth_header = request.headers.get("Authorization")
    if auth_header:
        token = auth_header.replace("Bearer ", "")
        try:
            # Microsoft's public keys
            decoded = jwt.decode(
                token,
                options={"verify_signature": False},  # Graph uses app secret validation, not JWT
                audience=app_id,
                issuer="https://sts.windows.net/{tenant-id}/"
            )
        except jwt.InvalidTokenError:
            raise HTTPException(401)

    # 3. Parse change notification
    payload = await request.json()
    for item in payload.get("value", []):
        # Verify clientState to prevent subscription hijacking
        if item.get("clientState") != "conduit-v1":
            raise HTTPException(403, "Invalid clientState")

        # item["resource"] contains the chatMessage @odata.id
        # Fetch actual message content via Graph GET
        pass
```

**Note:** Graph change notifications don't include the full message content. You receive a notification with the message ID, then must make a separate GET request to retrieve the actual message.

### Outbound Posting Path

```python
from azure.identity import ClientSecretCredential
from msgraph import GraphServiceClient
import base64

async def post_to_teams_graph(
    channel_id: str,
    text: str,
    team_id: str,
    tenant_id: str,
    app_id: str,
    app_secret: str,
) -> str:
    # Authenticate
    credential = ClientSecretCredential(
        tenant_id=tenant_id,
        client_id=app_id,
        client_secret=app_secret,
    )

    client = GraphServiceClient(credential=credential)

    # Teams expects HTML-formatted content
    body = {
        "body": {
            "contentType": "html",
            "content": f"<div>{text}</div>"
        }
    }

    response = await client.teams[team_id].channels[channel_id].messages.post(
        body=body
    )

    # ✅ Returns actual chatMessage.id directly
    return response.id
```

**Advantage:** Direct API call returns durable `chatMessage.id` — much better for message mapping than Bot Framework's activity ID.

### Channel-Level Event Support

| Event Type | Via Change Notification | Limitations |
|------------|------------------------|-------------|
| Message created | ✅ `created` event | Full message requires separate GET |
| Message updated | ✅ `updated` event | |
| Message deleted | ✅ `deleted` event | |
| Read receipts | ❌ Not supported | |
| Reactions | ❌ Not exposed | Separate API |
| Member added/removed | ❌ Not exposed | Use separate Graph subscriptions |

**Subscription Granularity:**
- Can subscribe per channel: `/teams/{team-id}/channels/{channel-id}/messages`
- Can subscribe per team: `/teams/{team-id}/channels/*/messages`
- Maximum 1000 subscriptions per tenant (hard limit)
- Subscription expires every 24 hours (must renew)

### Latency Characteristics

**Documented by Microsoft:**
- Change notifications are **not guaranteed** to be real-time
- Typical latency: **30 seconds to 5 minutes**
- High-volume tenants may see throttling
- No SLA on notification delivery

**Impact on Conduit v1:**
- Users see a 30s–5min delay for cross-platform messages
- Eliminates "real-time collaboration" feel
- May cause confusion (did my message send? did it relay?)
- PRD §10.4 "Loop prevention" becomes harder (duplicate detection window expands)

### Library Maintenance/EOL Signals

- **Status:** Stable, GA — Graph is Microsoft's strategic API
- **Python SDK:** `msgraph-sdk-python` — actively maintained (last update April 2026)
- **Breaking Changes:** Less risk than beta SDKs, но Graph API evolves rapidly
- **Documentation:** Comprehensive, but change notifications are a small corner of the docs
- **Migration Path:** Graph is strategic — long-term stability guaranteed

### Python Ecosystem Support

- **PyPI:** `msgraph-sdk-python`, `azure-identity`, `azure-core`
- **Documentation:** Good Python samples for Graph, fewer for change notifications
- **Async Support:** ✅ Full async support
- **Type Safety:** ✅ Typed client

### Pros for Conduit v1

1. ✅ **Direct `chatMessage.id`** — No secondary lookup needed for message mapping
2. ✅ **RSC support** — Can subscribe per channel with team owner consent
3. ✅ **Strategic API** — Graph is Microsoft's long-term direction
4. ✅ **Python SDK** — Official, maintained

### Cons for Conduit v1

1. 🚨 **30s–5min latency** — Eliminates real-time feel (dealbreaker for collaboration)
2. ⚠️ **Subscription management** — Auto-renew every 24h, max 1000 subscriptions
3. ⚠️ **Two-hop flow** — Notification → GET for message content (more latency)
4. ⚠️ **Limited event coverage** — No reactions, no member events (separate subscriptions)
5. ⚠️ **More complex state** – Must track subscription lifecycle, handle failed renewals

---

## Deep Dive: Bot Framework vs Graph Change Notifications

### Latency Comparison

| Scenario | Bot Framework | Graph Notifications |
|----------|---------------|---------------------|
| Message sent → Ingress received | < 1s (webhook) | 30s–5min |
| Message processed → Outbound sent | < 1s | < 1s (same) |
| End-to-end relay | < 2s | 32s–5min+ |
| Thread reply latency | < 2s | 32s–5min+ |

**Conclusion:** For a collaboration tool, Graph notifications are unacceptable for message relay.

### ID Resolution Comparison

| Aspect | Bot Framework | Graph |
|--------|---------------|-------|
| Ingress ID provided | `activity.id` | `chatMessage.id` |
| Outbound ID returned | `response.id` (activity ID) | `response.id` (actual message ID) |
| Loop prevention risk | Medium (activity IDs may not match) | Low (durable message IDs) |
| Additional complexity | May need Graph lookup for durability | None |

**Conclusion:** Graph wins on ID durability, but bot framework's activity IDs are sufficient for v1 if stored in `message_map`.

### Complexity Comparison

| Aspect | Bot Framework | Graph |
|--------|---------------|-------|
| Setup complexity | Medium (Azure AD + Bot Service) | Medium (Azure AD + Graph registration) |
| Authentication complexity | Low (built-in JWT verification) | Low (SDK handles auth) |
| Subscription management | None (bot is always active) | High (renew every 24h, error handling) |
| Error handling | Medium (connector errors) | High (subscription errors, throttling) |
| State to manage | None | Subscription IDs, expiry tokens |

**Conclusion:** Bot framework has lower operational complexity due to no subscription lifecycle.

### Feature Coverage Comparison

| Feature | Bot Framework | Graph |
|---------|---------------|-------|
| Message relay | ✅ | ✅ (late) |
| Member tracking | ✅ (conversationUpdate) | ❌ (separate subscription) |
| Reactions | ✅ (messageReaction) | ❌ (separate API) |
| Edits | ✅ (messageUpdate) | ✅ |
| Deletes | ✅ (messageDelete) | ✅ |
| Message content in webhook | ✅ Full payload | ❌ Only ID + reference |

**Conclusion:** Bot framework provides a unified event model; Graph requires combining multiple subscriptions.

---

## Recommendation: Bot Framework with RSC

### Decision for Conduit v1

**Use Microsoft Bot Framework + `botframework-connector` with Resource-Specific Consent.**

### Rationale

1. **Real-time latency is non-negotiable** for a collaboration bridge. Graph notifications introduce 30s–5min delays that would make the product feel broken to end users.

2. **Bot Framework is mature and stable** — Years of production use, no Python SDK issues, active maintenance.

3. **RSC governance fits v1 model** — Team owners grant consent at channel level, not org-wide admin consent. This aligns with PRD §15.

4. **Unified event model reduces complexity** — One webhook receives all events (message, edit, delete, reaction, member change). Graph requires managing multiple subscriptions.

5. **Activity IDs are sufficient for v1** — While not durable `chatMessage.id`s, activity IDs work fine for:
   - Message mapping in `message_map`
   - Loop prevention (bot filters own messages)
   - Deduplication (source event tracking)
   - Enhanced durability can be added in v1.1 or v2 via optional Graph lookup

6. **Lower operational complexity** — No subscription renewal, no hard subscription limits, simpler error handling.

7. **Python ecosystem alignment** — Official async SDK, comprehensive documentation, strong community.

### M365 Agents SDK Assessment

**Status:** ❌ Not ready for v1

- No official Python SDK as of May 2026
- Primarily a TypeScript/.NET initiative
- Strategic direction but not production-ready for Python workloads
- Can be revisited in Enhanced Identity Mode if Python support arrives

### Future Consideration: Hybrid Approach (v1.1 or v2)

**If needed, implement partial Graph integration for durability:**

```python
# Relay engine tracks activity.id from Bot Framework
# Optional: Follow-up Graph GET to retrieve chatMessage.id
# Store both in message_map for cross-platform references
# This gives durability + real-time latency
```

**Use cases for Graph integration:**
- Permanent message references at scale
- Compliance requirements for message IDs
- Enhanced identity lookups
- Migration to full Graph if Bot Framework degrades

---

## Open Questions & Validation Needed

### 1. Activity ID Durability (High Priority)

**Question:** Do Bot Framework activity IDs change or rotate?

**Plan:** During Story -1.8 (Phase -1 exit demo):
- Post a message in Teams
- Capture `activity.id` from response
- Record it in `message_map`
- Wait 24 hours, then try to retrieve the message
- Verify if the same `activity.id` still references the message

**Mitigation:** If activity IDs are unstable:
- Add optional Graph lookup in v1.1
- Store both `activity.id` and `chatMessage.id` in `message_map`

### 2. Service URL Handling (Medium Priority)

**Question:** Does the `service_url` in incoming activities vary by geography?

**Plan:**
- Test inbound messages from multiple regions
- Store `service_url` per activity
- Ensure outbound calls use correct regional endpoint

**Mitigation:**
- Bot Framework SDK handles this automatically
- Store `service_url` in relay state for transparency

### 3. Throttling and Rate Limits (Medium Priority)

**Question:** What are the limits for Bot Framework outbound posting?

**Plan:**
- Review Bot Framework documentation for rate limits
- Implement exponential backoff in retry worker
- Alert operator on sustained throttling

**Expected limits** (preliminary research):
- ~4000 messages per minute per bot
- Per-conversation throttling may apply
- Use built-in retry logic from SDK

---

## ADR-003 Rewrite (Draft)

### ADR-003: Teams Bot Framework with RSC, not Graph Change Notifications

**Status:** Accepted
**Date:** May 10, 2026
**Context:** Conduit v1 messaging bridge, Story -1.4 SDK spike

#### Decision

Use **Microsoft Bot Framework + `botframework-connector` with Resource-Specific Consent (RSC)** for Teams ingress and egress.

#### Rationale

1. **Latency requirements:** Bot Framework delivers messages via webhook push with <1s latency. Graph change notifications have 30s–5min latency by design, which would make the collaboration bridge feel broken to end users.

2. **RSC governance fit:** Resource-Specific Consent allows team owners to grant bot access to specific channels without requiring global admin consent. This aligns with the PRD's v1 "Standard Slack Mode" positioning and avoids Enterprise-only assumptions.

3. **Maturity and stability:** Bot Framework has years of production use, official Python async SDK, and active maintenance. M365 Agents SDK has no official Python SDK as of May 2026.

4. **Unified event model:** One webhook endpoint receives all events (message, edit, delete, reaction, member tracking). Graph requires managing multiple subscriptions per channel with 24h renewal cycles and hard 1000-subscription limits.

5. **Lower operational complexity:** Bot Framework requires no subscription lifecycle management. Graph change notifications require automatic renewal, error handling for subscription failures, and tracking subscription state across restarts.

6. **ID sufficiency for v1:** While Bot Framework returns `activity.id` rather than durable `chatMessage.id`, this is sufficient for v1's requirements (message mapping, deduplication, loop prevention). Enhanced durability can be added in v1.1 via optional Graph lookup.

7. **Python ecosystem:** Official `botbuilder-core`, `botbuilder-schema`, and `botframework-connector` packages with full asyncio support and comprehensive documentation.

#### Alternatives Considered

**Option 1: Microsoft 365 Agents SDK**
- **Rejected:** No official Python SDK as of May 2026. Primarily TypeScript/JavaScript initiative.
- **Future:** Revisit in 2027 if Python SDK matures, especially for Enhanced Identity Mode AI capabilities.

**Option 2: Graph `chatMessage` Change Notifications**
- **Rejected:** 30s–5min latency makes real-time collaboration feel broken.
- **Rejected:** Requires managing 1000 subscriptions per tenant, 24h renewal cycles.
- **Rejected:** Limited event coverage — no reactions, no membership events in one subscription.
- **Rejected:** Two-hop pattern (notification → GET for content) adds complexity and latency.
- **Future:** Can be combined with Bot Framework in v1.1 for enhanced message durability.

#### Implementation Approach

1. **Ingress:** `/teams/webhook` endpoint using `BotFrameworkAdapter` with automatic JWT verification
2. **Egress:** `ConnectorClient` via `botframework-connector` for outbound posting
3. **Permissions:** RSC at team/channel level (`ChatMessage.Read.Group`, `ChatMessage.Send.Group`)
4. **Event handling:** Unified event handler for message, edit, delete, reaction, conversationUpdate
5. **ID mapping:** Store `activity.id` as canonical identifier; optional Graph lookup in v1.1

#### Future Enhancements

- **v1.1/2.0:** Hybrid Bot Framework + Graph for enhanced durability (lookup `chatMessage.id` after posting)
- **Enhanced Identity Mode:** Evaluate M365 Agents SDK for AI-powered features when Python support arrives
- **Compliance mode:** Full Graph integration if client requires durable message references
- **Migration path:** Bot Framework remains stable; M365 Agents SDK migration tooling exists if needed later

#### References

- [Bot Framework Documentation](https://docs.microsoft.com/en-us/azure/bot-service/)
- [Bot Framework Python SDK](https://github.com/microsoft/botbuilder-python)
- [Resource-Specific Consent for Teams](https://docs.microsoft.com/en-us/microsoftteams/platform/rsc/)
- [Graph Change Notifications](https://docs.microsoft.com/en-us/graph/api/resources/webhooks)

---

## Next Steps

1. ✅ Document SDK comparison (this document)
2. ✅ Rewrite ADR-003 (above)
3. ⏳ **Pending:** Create prototype code (`src/bridge/teams_adapter.py`)
4. ⏳ **Pending:** Create smoke test script (`tests/smoke/teams_hello_world.py`)
5. ⏳ **Pending:** Document integration with real Teams tenant (requires Story -1.3)

---

**Document End**