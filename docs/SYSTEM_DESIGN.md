# Cross-Platform Messaging Bridge — System Design

**Version:** 0.1 — Draft  
**Date:** May 9, 2026  
**Audience:** Engineering team  
**Status:** In review  
**Supersedes:** None  
**References:** [`CrossPlatformMessagingBridge.md`](./CrossPlatformMessagingBridge.md) (PRD v0.2)

---

## 1. Architecture Decision Records

### ADR-001: Python monolith, not microservices

**Decision:** Single Python process (FastAPI + asyncio background tasks) packaged as one Docker image.

**Rationale:**
- v1 is single-tenant, low volume (< 100 msgs/min). A monolith is simpler to build, test, deploy, and operate.
- All three functions (webhook API, admin UI, retry worker) share the same database and secret store — no benefit to network-hopping between them.
- FastAPI's `lifespan` context manager can start/stop the retry worker as an asyncio task within the same event loop.
- BitStorm's ecosystem uses Python/FastAPI (`krisp-to-attio`, `mcp-doc-repo`, `claims-copilot-api`). Consistent tooling, linters, and CI.

**Alternatives considered:**
- Go single binary: faster startup, smaller image, but no existing BitStorm Go web service, and fewer available libraries for Slack/Teams SDKs.
- Separate worker container: adds ECS task coordination for v1 scale with no operational benefit. Can be split later if needed.

### ADR-002: Postgres-backed queue, not external broker

**Decision:** The `relay_event` table is the retry queue. The background worker polls with `SELECT ... FOR UPDATE SKIP LOCKED`.

**Rationale:**
- No additional infrastructure (no Redis, SQS, RabbitMQ).
- `relay_event` is already the canonical event-tracking table — making it the queue avoids dual-write consistency problems.
- `SKIP LOCKED` provides concurrent-safe work distribution if we ever scale to multiple replicas.
- v1 volume projections (tens of messages per minute) don't justify a dedicated broker.

**Future:** If volume increases, migrate to SQS with the `relay_event` table as the outbox pattern.

### ADR-003: Teams Bot Framework, not Graph Change Notifications

**Decision:** Use Bot Framework activity handler for Teams ingress.

**Rationale:**
- Real-time delivery (webhook push), no polling latency.
- JWT validation is built into `botframework-connector`.
- Bot posts messages naturally via `turn_context.send_activity()` — same path for ingress and egress.
- Graph `chatMessage` change notifications require `ChannelMessage.Read.All` (broad read permission) and have up to 5-minute latency.

**Future:** RSC (Resource-Specific Consent) should be evaluated in Phase 2 for finer-grained access.

### ADR-004: HTMX + Jinja2 for Admin UI

**Decision:** Server-rendered HTML with HTMX for interactivity. No separate JavaScript build pipeline.

**Rationale:**
- Single Docker image mandate — admin UI is just another set of FastAPI routes.
- No JS framework, no `node_modules`, no webpack/vite build step.
- HTMX provides table sorting, filtering, form submissions, and modal dialogs without a SPA.
- The admin UI is for operators (internal, small audience), not end users. Fidelity expectations are modest.

### ADR-005: Workspace-level Slack app install

**Decision:** Distribute the Slack app as a workspace-level install, not org-level.

**Rationale:**
- PRD locks in "No Slack Enterprise Grid requirement." This is the only install model available to standard workspaces.
- No `admin.*` scopes. The app requests only `channels:read`, `channels:history`, `chat:write`, `users:read`, `users:read.email`, `team:read`.
- OAuth flow: `/slack/install` → Slack OAuth → callback stores bot token in Postgres (encrypted at rest) and Secrets Manager.

---

## 2. Technology Stack

| Layer | Choice | Version |
|-------|--------|---------|
| Language | Python | 3.12 |
| Web framework | FastAPI | latest |
| Async DB driver | SQLAlchemy (async) + asyncpg | 2.0+ |
| Migrations | Alembic | latest |
| Slack SDK | `slack-sdk` (official) | latest |
| Teams/Bot SDK | `botframework-connector` | latest |
| Admin UI | Jinja2 + HTMX + Tailwind CSS (CDN) | — |
| Logging | `structlog` (structured JSON) | latest |
| Metrics | `prometheus-fastapi-instrumentator` | latest |
| HTTP client | `httpx` (async) | latest |
| Template engine | Jinja2 | built-in FastAPI |
| Container base | `python:3.12-slim` | — |
| Dev tunnel | `ngrok` or `cloudflared` | — |
| IaC | Terraform | latest |
| CI | GitHub Actions | — |

**Package manager:** `uv` (consistent with other recent BitStorm Python projects).

---

## 3. Process & Container Topology

### 3.1 Single container, one process

```
┌─────────────────────────────────────────────────────────┐
│  bridge:latest (single uvicorn process)                  │
│                                                          │
│  ┌─────────────────────┐  ┌──────────────────────────┐  │
│  │  FastAPI app         │  │  asyncio background tasks │  │
│  │                      │  │                           │  │
│  │  Port 8080:          │  │  • retry_worker()         │  │
│  │  /slack/webhook      │  │    polls relay_event      │  │
│  │  /slack/install      │  │    every 5s               │  │
│  │  /slack/oauth        │  │                           │  │
│  │  /teams/webhook      │  │  • cleanup_worker()       │  │
│  │  /admin/*            │  │    prunes old observations │  │
│  │  /health/*           │  │    and relay_event rows    │  │
│  │  /metrics            │  │    per retention config    │  │
│  │  /version            │  │                           │  │
│  └─────────────────────┘  └──────────────────────────┘  │
│                          │                               │
└──────────────────────────┼───────────────────────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         Postgres    Secrets Store    S3
         (RDS)       (ASM / local)   (optional)
```

### 3.2 ECS Fargate configuration (production)

| Parameter | Value |
|-----------|-------|
| Task CPU | 512 (.25 vCPU) |
| Task memory | 1024 MB |
| Desired count | 1 (pilot) / 2 (production) |
| Port | 8080 |
| Health check | `/health/ready` |
| Subnets | Private (no public IP on task) |
| Ingress | Via ALB only |

### 3.3 Docker Compose (development)

```yaml
services:
  bridge:
    build: .
    ports:
      - "8080:8080"
    environment:
      - CONFIG_PATH=/etc/bridge/config.yaml
      - SECRETS_BACKEND=file
      - SECRETS_FILE=/etc/bridge/secrets.yaml
      - DATABASE_URL=postgresql+asyncpg://bridge:bridge@postgres:5432/bridge
    volumes:
      - ./config.dev.yaml:/etc/bridge/config.yaml:ro
      - ./secrets.dev.yaml:/etc/bridge/secrets.yaml:ro
    depends_on:
      postgres:
        condition: service_healthy

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: bridge
      POSTGRES_PASSWORD: bridge
      POSTGRES_DB: bridge
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U bridge"]
      interval: 2s
      retries: 10

  tunnel:
    image: cloudflare/cloudflared:latest
    command: tunnel --url http://bridge:8080
```

---

## 4. Component Specifications

### 4.1 Ingress / Request Verification

Responsible for authenticating every inbound request before it reaches the relay engine.

#### Slack Ingress (`/slack/webhook`)

```python
async def slack_webhook(request: Request):
    # 1. Read raw body
    body = await request.body()
    timestamp = request.headers.get("X-Slack-Request-Timestamp")
    signature = request.headers.get("X-Slack-Signature")

    # 2. Verify signature
    verifier = SlackSignatureVerifier(signing_secret)
    if not verifier.is_valid(body=body, timestamp=timestamp, signature=signature):
        raise HTTPException(401)

    # 3. Check replay window (5 min)
    if abs(time() - int(timestamp)) > 300:
        raise HTTPException(401, detail="Request too old")

    # 4. Check for Slack URL verification challenge
    payload = json.loads(body)
    if payload.get("type") == "url_verification":
        return {"challenge": payload["challenge"]}

    # 5. Acknowledge immediately, process async
    background_tasks.add_task(relay_engine.handle_slack_event, payload)
    return Response(status_code=200)
```

#### Teams Ingress (`/teams/webhook`)

```python
async def teams_webhook(request: Request):
    # 1. Validate JWT/Token using Bot Framework Connector
    auth_header = request.headers.get("Authorization")
    connector = ConnectorClient(credentials)

    # botframework-connector handles:
    #   - JWT signature verification
    #   - Token issuer validation
    #   - Audience check
    #   - Service URL validation
    claims = await connector.verify(auth_header)

    # 2. Parse activity from body
    body = await request.json()
    activity = Activity.deserialize(body)

    # 3. Acknowledge, process async
    background_tasks.add_task(relay_engine.handle_teams_activity, activity)
    return Response(status_code=200)
```

#### Request model

| Field | Slack | Teams |
|-------|-------|-------|
| Authentication | HMAC-SHA256 signing secret | JWT (Bot Framework) |
| Replay window | 5 minutes | JWT `exp` + leeway |
| Idempotency key | `event_id` (per-event UUID) | `activity.id` |
| URL verification | Challenge-response | Not needed (Bot Framework registers endpoint) |

### 4.2 Relay Engine

The central orchestrator. Stateless (all state in Postgres). Converts platform events into a normalized internal model, then dispatches to the destination adapter.

#### Internal event model

```python
@dataclass
class RelayEvent:
    event_id: UUID
    platform: Literal["slack", "teams"]
    source_event_id: str          # Slack event_id or Teams activity.id
    source_channel_id: str
    source_user_id: str
    source_message_id: str        # Slack ts or Teams message id
    source_thread_id: str | None  # Slack thread_ts or Teams conversation parent
    message_type: str             # "message", "thread_reply", "edit", "delete"
    content_text: str             # Plain text body
    content_mrkdwn: str           # Raw platform markup
    mentions: list[Mention]
    attachments: list[Attachment]
    created_at: datetime
```

#### Channel resolution

```sql
SELECT pair_id, slack_channel_id, teams_team_id, teams_channel_id,
       direction, identity_policy, status
FROM channel_map
WHERE (slack_channel_id = $1 AND direction IN ('bidirectional', 'slack_to_teams'))
   OR (teams_channel_id = $1 AND direction IN ('bidirectional', 'teams_to_slack'))
  AND status = 'active'
```

Channel states: `active`, `paused`, `error`, `deleted`.

#### Deduplication (before processing)

```sql
-- Check if we've already seen this source event
SELECT status FROM relay_event WHERE source_event_id = $1 AND platform = $2;

-- If status = 'completed': return (idempotent)
-- If status = 'processing': check age; if > 5 min, take over (stale processing detection)
-- If not found: INSERT with status 'pending'
```

#### Loop prevention (before posting to destination)

```python
# 1. Skip if source user is the bridge bot itself
if event.source_user_id == self_bot_id:
    return  # already handled in adapter layer

# 2. Check message_map for existing destination mapping
existing = await db.execute(
    select(message_map).where(
        or_(
            message_map.c.slack_ts == event.source_message_id,
            message_map.c.teams_message_id == event.source_message_id,
        )
    )
)
if existing:
    return  # this message has already been relayed

# 3. Check content_hash for near-duplicates
duplicate = await db.execute(
    select(message_map).where(
        and_(
            message_map.c.content_hash == event.content_hash,
            message_map.c.created_at > datetime.utcnow() - timedelta(minutes=5),
        )
    )
)
if duplicate:
    return  # same content recently relayed
```

#### Relay flow (pseudocode)

```python
async def handle_event(event: RelayEvent, db: AsyncSession):
    # 1. Check channel mapping
    channel = await resolve_channel(event, db)
    if not channel:
        await audit_log("unmapped_channel_dropped", event)
        return

    # 2. Check identity policy
    if channel.identity_policy == "disabled":
        await audit_log("channel_disabled", event)
        return

    # 3. Resolve sender identity
    sender = await identity_service.resolve(event, db)

    # 4. If strict_mapped_only and sender is unmapped
    if channel.identity_policy == "strict_mapped_only" and not sender.is_mapped:
        await audit_log("unmapped_sender_rejected", event)
        return

    # 5. Parse and translate mentions
    translated_text, unmapped_mentions = await mention_service.translate(
        event.content_mrkdwn, event.platform, channel.destination_platform, db
    )
    for m in unmapped_mentions:
        await audit_log("unresolved_mention", event, mention=m)

    # 6. Render destination message
    rendered = await presentation_service.render(
        platform=channel.destination_platform,
        text=translated_text,
        original_mrkdwn=event.content_mrkdwn,
        sender=sender,
        thread_parent=event.source_thread_id,
    )

    # 7. Post to destination
    try:
        dest_msg_id = await adapters[channel.destination_platform].post_message(
            channel=channel,
            rendered=rendered,
        )

        # 8. Record in message_map
        await db.execute(
            insert(message_map).values(
                pair_id=channel.pair_id,
                content_hash=sha256(event.content_text),
                **source_and_dest_ids(event, dest_msg_id, channel),
            )
        )

        # 9. Mark event complete
        await db.execute(
            update(relay_event)
            .where(relay_event.c.event_id == event.event_id)
            .values(status="completed")
        )

        await audit_log("relay_success", event, dest_msg_id)

    except TransientError as e:
        # Queue for retry
        await db.execute(
            update(relay_event)
            .where(relay_event.c.event_id == event.event_id)
            .values(
                status="failed",
                attempt_count=relay_event.c.attempt_count + 1,
                last_error=str(e),
                next_retry_at=backoff(event.attempt_count),
            )
        )

    except PermanentError as e:
        # Dead-letter
        await db.execute(
            update(relay_event)
            .where(relay_event.c.event_id == event.event_id)
            .values(status="dead_lettered", last_error=str(e))
        )
        await audit_log("relay_failure", event, error=str(e))

    await db.commit()
```

### 4.3 Slack Adapter

#### Inbound (Events API)

Subscribes to `message.channels` event. The bridge app must be added to each mapped public channel.

Event subscriptions:
```
message.channels
```

The adapter filters:
- Ignore messages where `event.bot_id == self.bot_id` (prevents loop at ingress)
- Ignore `message_changed` and `message_deleted` subtypes (deferred to Phase 2)
- Extract `text`, `thread_ts`, `user`, `channel`, `ts`, `event_ts`

#### Outbound (Web API)

```python
async def post_message(
    channel: ChannelPair,
    rendered: RenderedMessage,
) -> str:
    client = WebClient(token=await get_bot_token())

    kwargs = {
        "channel": channel.slack_channel_id,
    }

    # Render as blocks if thread reply, else as message
    if rendered.thread_ts:
        kwargs["thread_ts"] = rendered.thread_ts

    # Bot-header mode: message text with attribution header
    kwargs["text"] = rendered.body
    kwargs["blocks"] = rendered.blocks  # optional richer formatting

    response = client.chat_postMessage(**kwargs)
    return response["ts"]  # Slack message timestamp used as ID
```

#### Token management

- Bot token stored in Secrets Manager (production) or local file (dev)
- On `token_revoked` event, log alert and mark adapter unhealthy
- Token rotation is an explicit operator action with a runbook step

### 4.4 Teams Adapter

#### Inbound (Bot Framework Activity Handler)

```python
class BridgeActivityHandler(ActivityHandler):
    async def on_message_activity(self, turn_context: TurnContext):
        activity = turn_context.activity

        # Ignore messages from our own bot
        if activity.from_property.id == self.bot_id:
            return

        # Build internal event
        event = RelayEvent(
            platform="teams",
            source_event_id=activity.id,
            source_channel_id=activity.channel_data["teamsChannelId"],
            source_user_id=activity.from_property.id,
            source_message_id=activity.id,
            source_thread_id=activity.conversation.id,
            content_text=activity.text,
            content_mrkdwn=self._parse_mentions(activity),
            ...
        )
        # Dispatch to relay engine
        await self.relay_engine.handle_teams_activity(event)
```

Activity types handled in v1:
- `message` — relay text content
- `conversationUpdate` — track member add/remove for identity observations (optional)

#### Outbound (Bot Framework)

```python
async def post_message(
    channel: ChannelPair,
    rendered: RenderedMessage,
) -> str:
    connector = ConnectorClient(credentials)
    conversation = ConversationAccount(id=channel.teams_channel_id)

    activity = Activity(
        type=ActivityTypes.message,
        text=rendered.body,
        attachments=rendered.attachments,  # for future card rendering
    )

    if rendered.thread_parent:
        # Reply in conversation thread
        activity.reply_to_id = rendered.thread_parent

    response = await connector.conversations.send_to_conversation(
        conversation_id=channel.teams_channel_id,
        activity=activity,
    )
    return response.id
```

### 4.5 Identity Service

#### Resolution logic

```python
async def resolve(
    platform: str,
    platform_user_id: str,
    db: AsyncSession,
) -> Identity:
    # 1. Try exact match in identity_map
    result = await db.execute(
        select(identity_map).where(
            (identity_map.c.slack_user_id == platform_user_id)
            if platform == "slack"
            else (identity_map.c.teams_user_id == platform_user_id)
        )
    )
    existing = result.scalar_one_or_none()

    if existing and existing.status == "mapped":
        return Identity.from_map(existing)

    # 2. Record observation (idempotent upsert)
    await db.execute(
        merge(identity_observation).values(
            platform=platform,
            platform_user_id=platform_user_id,
            email=await lookup_email(platform, platform_user_id),
            display_name=await lookup_display_name(platform, platform_user_id),
            avatar_url_hash=await hash_avatar(platform, platform_user_id),
            last_seen_at=func.now(),
        )
    )

    # 3. Attempt suggestion by email
    email = await lookup_email(platform, platform_user_id)
    if email:
        opposite_platform = "teams" if platform == "slack" else "slack"
        match = await db.execute(
            select(identity_observation).where(
                and_(
                    identity_observation.c.platform == opposite_platform,
                    func.lower(identity_observation.c.email) == email.lower(),
                )
            )
        )
        if match_rows := match.scalars().all():
            if len(match_rows) == 1:
                # Single match → create suggestion
                await create_suggestion(source=observation, target=match_rows[0])
                return Identity(status="suggested", ...)
            else:
                # Multiple matches → conflict
                return Identity(status="conflict", candidates=match_rows)

    # 4. No match → unresolved
    return Identity(status="unresolved", observation=observation)
```

#### Identity matching strategy

| Priority | Method | Confidence | Auto-action |
|----------|--------|------------|-------------|
| 1 | Exact email match (case-insensitive) | High | Create `suggested` record |
| 2 | Display name similarity (> 0.85) | Medium | Create `suggested` record with lower confidence |
| 3 | Manual admin mapping | Definitive | Mark `mapped` |
| 4 | CSV import | Definitive | Mark `mapped` |
| 5 | No match | — | `unresolved` |

#### Mention parsing and translation

```python
class MentionService:
    # Slack mention format: <@U123|name> or <@U123>
    SLACK_MENTION_RE = re.compile(r"<@([A-Z0-9]+)(?:\|[^>]+)?>")

    # Teams mention format: <at>Name</at> with entities in activity
    TEAMS_MENTION_RE = re.compile(r"<at>(.+?)</at>")

    async def translate(
        self,
        text: str,
        source_platform: str,
        dest_platform: str,
        db: AsyncSession,
    ) -> tuple[str, list[UnmappedMention]]:
        if source_platform == "slack":
            mentions = self.SLACK_MENTION_RE.finditer(text)
        else:
            mentions = self.TEAMS_MENTION_RE.finditer(text)

        unmapped = []
        result = text

        for m in mentions:
            if source_platform == "slack":
                slack_id = m.group(1)
                # Find mapped Teams user
                mapped = await db.execute(
                    select(identity_map).where(
                        identity_map.c.slack_user_id == slack_id,
                        identity_map.c.status == "mapped",
                    )
                )
                mapped = mapped.scalar_one_or_none()
                if mapped:
                    # Replace with Teams @mention
                    result = result.replace(
                        m.group(0),
                        f'<at>{mapped.display_name}</at>',
                    )
                else:
                    unmapped.append(UnmappedMention(
                        platform="slack",
                        user_id=slack_id,
                        text=m.group(0),
                    ))

            elif source_platform == "teams":
                teams_name = m.group(1)
                # Find mapped Slack user by display_name
                mapped = await db.execute(
                    select(identity_map).where(
                        identity_map.c.display_name == teams_name,
                        identity_map.c.status == "mapped",
                    )
                )
                mapped = mapped.scalar_one_or_none()
                if mapped:
                    result = result.replace(
                        m.group(0),
                        f'<@{mapped.slack_user_id}>',
                    )
                else:
                    unmapped.append(UnmappedMention(
                        platform="teams",
                        text=m.group(0),
                    ))

        return result, unmapped
```

### 4.6 Presentation Service

Renders destination messages with platform-appropriate formatting and attribution.

#### Bot-header rendering (v1 default)

```python
async def render(
    platform: str,
    text: str,
    sender: Identity,
    thread_parent: str | None,
) -> RenderedMessage:
    header = f"*{sender.display_name} via {sender.source_platform}*\n{sender.email}\n"

    if platform == "slack":
        return RenderedMessage(
            body=f"{header}\n{text}",
            thread_ts=thread_parent,
            blocks=None,  # plain text in v1
        )
    elif platform == "teams":
        return RenderedMessage(
            body=f"{header}\n{text}",
            thread_parent=thread_parent,
            # Future: Teams adaptive card for richer attribution
            attachments=None,
        )
```

#### Format conversion (basic)

| Element | Slack mrkdwn | Teams markdown |
|---------|-------------|----------------|
| Bold | `*text*` | `**text**` (pass-through) |
| Italic | `_text_` | `*text*` |
| Strikethrough | `~text~` | `~~text~~` |
| Inline code | `` `code` `` | `` `code` `` |
| Code block | ` ``` ` fences | ` ``` ` fences |
| Links | `<url\|label>` | `[label](url)` |
| Lists | `• item` | `- item` |
| Blockquotes | `> text` | `> text` |

v1 approach: normalize both to a common subset, then emit the destination format. Strip unsupported elements rather than crash.

### 4.7 Admin UI + API

#### Route structure

```
/admin/                         → GET    → Dashboard redirect
/admin/login                    → GET/POST → OAuth login flow
/admin/logout                   → POST   → Clear session

/admin/channels                 → GET    → Channel pair list (HTMX table)
/admin/channels/new             → GET/POST → Create channel pair form
/admin/channels/{pair_id}       → GET    → Channel pair detail
/admin/channels/{pair_id}/edit  → GET/POST → Edit channel pair
/admin/channels/{pair_id}/pause → POST   → Pause relay
/admin/channels/{pair_id}/resume→ POST   → Resume relay
/admin/channels/{pair_id}/delete→ POST   → Delete channel pair
/admin/channels/{pair_id}/smoke → POST   → Smoke test

/admin/identities               → GET    → Identity list (searchable, filterable)
/admin/identities/suggested     → GET    → Suggested matches queue
/admin/identities/unresolved    → GET    → Unresolved identities queue
/admin/identities/{id}          → GET    → Identity detail
/admin/identities/{id}/approve  → POST   → Approve suggestion
/admin/identities/{id}/map      → POST   → Manual map
/admin/identities/{id}/display  → POST   → Mark display-only
/admin/identities/{id}/suspend  → POST   → Suspend
/admin/identities/{id}/restore  → POST   → Restore
/admin/identities/import        → GET/POST → CSV import
/admin/identities/export        → GET    → CSV export

/admin/mentions                 → GET    → Unresolved mention queue

/admin/audit                    → GET    → Audit log viewer (paginated, filterable)

/admin/health                   → GET    → Health dashboard (HTMX partial, auto-refresh)

/admin/config                   → GET    → View loaded config + metadata
/admin/config/validate          → POST   → Validate config changes
/admin/config/reload            → POST   → Reload config (best-effort)

/admin/api/*                    → JSON API endpoints (underlying the HTMX UI)
```

#### API response format (JSON API endpoints)

```json
{
  "channels": [
    {
      "pair_id": "dev-main",
      "slack_channel_id": "C123",
      "slack_channel_name": "bridge-dev",
      "teams_team_id": "guid",
      "teams_channel_id": "guid",
      "teams_channel_name": "bridge-dev",
      "direction": "bidirectional",
      "identity_policy": "display_fallback",
      "status": "active",
      "last_relay_at": "2026-05-09T14:30:00Z",
      "error_count": 0
    }
  ]
}
```

#### Auth (admin UI)

- OAuth 2.0 with PKCE against a configurable OIDC provider (Google Workspace by default for BitStorm, configurable per deployment)
- Session stored as signed JWT in an HTTP-only cookie
- Roles: `operator` (full access), `viewer` (read-only access to audit, health, config)
- CSRF token on all state-changing POST requests

### 4.8 Audit Service

Append-only log. All writes, no updates, no deletes.

```python
async def record(
    db: AsyncSession,
    event_type: AuditEventType,
    *,
    actor_type: str = "system",
    actor_id: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    severity: str = "info",
    payload: dict | None = None,
    correlation_id: str | None = None,
):
    # Redact message content from payload before storing
    redacted = redact_message_content(payload)

    await db.execute(
        insert(audit_log).values(
            ts=func.now(),
            actor_type=actor_type,
            actor_id=actor_id,
            event_type=event_type.value,
            target_type=target_type,
            target_id=target_id,
            severity=severity,
            redacted_payload=json.dumps(redacted) if redacted else None,
            checksum=sha256(json.dumps(redacted, sort_keys=True)) if redacted else None,
        )
    )
```

Event types:

```python
class AuditEventType(enum.StrEnum):
    RELAY_SUCCESS = "relay_success"
    RELAY_FAILURE = "relay_failure"
    EVENT_DROPPED = "event_dropped"
    UNMAPPED_CHANNEL = "unmapped_channel"
    UNMAPPED_SENDER = "unmapped_sender"
    UNRESOLVED_MENTION = "unresolved_mention"
    IDENTITY_CREATED = "identity_created"
    IDENTITY_UPDATED = "identity_updated"
    IDENTITY_DELETED = "identity_deleted"
    CHANNEL_PAIR_CREATED = "channel_pair_created"
    CHANNEL_PAIR_UPDATED = "channel_pair_updated"
    CHANNEL_PAIR_DELETED = "channel_pair_deleted"
    TOKEN_REFRESH_FAILURE = "token_refresh_failure"
    ADMIN_LOGIN = "admin_login"
    ADMIN_LOGOUT = "admin_logout"
    PERMISSION_ERROR = "permission_error"
    CONFIG_ERROR = "config_error"
    SIGNATURE_INVALID = "signature_invalid"
```

### 4.9 Retry Worker

Background asyncio task, started in FastAPI's `lifespan`.

```python
async def retry_worker(app_state: AppState):
    while True:
        await asyncio.sleep(5)
        async with app_state.db.session() as db:
            # Fetch failed events due for retry
            result = await db.execute(
                select(relay_event).where(
                    and_(
                        relay_event.c.status.in_(["pending", "failed"]),
                        relay_event.c.next_retry_at <= func.now(),
                        relay_event.c.attempt_count < MAX_RETRIES,
                        relay_event.c.dead_lettered == False,
                    )
                )
                .order_by(relay_event.c.next_retry_at.asc())
                .limit(BATCH_SIZE)
                .with_for_update(skip_locked=True)
            )

            events = result.scalars().all()
            for event in events:
                # Mark as processing
                await db.execute(
                    update(relay_event)
                    .where(relay_event.c.id == event.id)
                    .values(status="processing")
                )
                await db.commit()

                # Re-run relay (call relay engine with the stored event data)
                try:
                    await relay_engine.retry_event(event, db)
                except Exception:
                    # Transient failures will update next_retry_at
                    # Permanent failures will be dead-lettered
                    pass
```

#### Retry backoff

```python
def backoff(attempt: int) -> int:
    # Exponential: 10s, 30s, 1m, 3m, 10m, 30m (max)
    delays = [10, 30, 60, 180, 600, 1800]
    idx = min(attempt, len(delays) - 1)
    return delays[idx]
```

`MAX_RETRIES = 6` (total ~37 minutes before dead-letter).

---

## 5. Database Schema

### 5.1 DDL

```sql
-- Extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enum types
CREATE TYPE direction_enum AS ENUM ('bidirectional', 'slack_to_teams', 'teams_to_slack');
CREATE TYPE channel_status_enum AS ENUM ('active', 'paused', 'error', 'deleted');
CREATE TYPE identity_status_enum AS ENUM (
    'unresolved', 'suggested', 'mapped', 'display_only', 'conflict', 'suspended'
);
CREATE TYPE identity_policy_enum AS ENUM (
    'display_fallback', 'require_mapping_for_mentions', 'strict_mapped_only', 'disabled'
);
CREATE TYPE relay_status_enum AS ENUM (
    'pending', 'processing', 'completed', 'failed', 'dead_lettered'
);

-- channel_map
CREATE TABLE channel_map (
    pair_id             VARCHAR(100) PRIMARY KEY,
    slack_team_id       VARCHAR(20)  NOT NULL,
    slack_channel_id    VARCHAR(20)  NOT NULL,
    slack_channel_name  VARCHAR(100),
    teams_tenant_id     UUID         NOT NULL,
    teams_team_id       UUID         NOT NULL,
    teams_channel_id    UUID         NOT NULL,
    teams_channel_name  VARCHAR(100),
    direction           direction_enum NOT NULL DEFAULT 'bidirectional',
    identity_policy     identity_policy_enum NOT NULL DEFAULT 'display_fallback',
    status              channel_status_enum NOT NULL DEFAULT 'active',
    is_private          BOOLEAN      NOT NULL DEFAULT FALSE,
    last_relay_at       TIMESTAMPTZ,
    error_count         INTEGER      NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_channel_map_slack ON channel_map(slack_team_id, slack_channel_id);
CREATE INDEX idx_channel_map_teams ON channel_map(teams_tenant_id, teams_team_id, teams_channel_id);

-- message_map
CREATE TABLE message_map (
    message_map_id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pair_id                 VARCHAR(100) NOT NULL REFERENCES channel_map(pair_id),
    source_platform         VARCHAR(10)  NOT NULL, -- 'slack' or 'teams'
    source_channel_id       VARCHAR(100) NOT NULL,
    source_message_id       VARCHAR(100) NOT NULL,
    source_thread_id        VARCHAR(100),
    dest_channel_id         VARCHAR(100) NOT NULL,
    dest_message_id         VARCHAR(100) NOT NULL,
    parent_message_map_id   UUID REFERENCES message_map(message_map_id),
    content_hash            VARCHAR(64)  NOT NULL, -- SHA-256
    relayed_by_bridge       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_message_map_source ON message_map(source_platform, source_channel_id, source_message_id);
CREATE INDEX idx_message_map_dest   ON message_map(dest_channel_id, dest_message_id);
CREATE INDEX idx_message_map_parent ON message_map(parent_message_map_id);
CREATE INDEX idx_message_map_hash   ON message_map(content_hash, created_at);

-- identity_map
CREATE TABLE identity_map (
    identity_id     UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    canonical_email VARCHAR(320),
    display_name    VARCHAR(200) NOT NULL,
    slack_team_id   VARCHAR(20),
    slack_user_id   VARCHAR(20),
    teams_tenant_id UUID,
    teams_user_id   UUID,
    teams_aad_oid   UUID,
    status          identity_status_enum NOT NULL DEFAULT 'unresolved',
    mapping_source  VARCHAR(50)  NOT NULL DEFAULT 'observation', -- 'observation', 'manual', 'csv_import', 'email_match'
    created_by      VARCHAR(100),
    updated_by      VARCHAR(100),
    last_seen_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_at_least_one_platform CHECK (
        slack_user_id IS NOT NULL OR teams_user_id IS NOT NULL
    )
);

CREATE UNIQUE INDEX idx_identity_map_slack ON identity_map(slack_team_id, slack_user_id) WHERE slack_user_id IS NOT NULL;
CREATE UNIQUE INDEX idx_identity_map_teams ON identity_map(teams_tenant_id, teams_user_id) WHERE teams_user_id IS NOT NULL;
CREATE INDEX idx_identity_map_email ON identity_map(LOWER(canonical_email)) WHERE canonical_email IS NOT NULL;
CREATE INDEX idx_identity_map_status ON identity_map(status);

-- identity_observation
CREATE TABLE identity_observation (
    observation_id      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    platform            VARCHAR(10)  NOT NULL, -- 'slack' or 'teams'
    platform_user_id    VARCHAR(100) NOT NULL,
    email               VARCHAR(320),
    display_name        VARCHAR(200) NOT NULL,
    avatar_url_hash     VARCHAR(64),
    first_seen_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    last_seen_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    candidate_identity_id UUID REFERENCES identity_map(identity_id),
    UNIQUE(platform, platform_user_id)
);

CREATE INDEX idx_observation_email ON identity_observation(LOWER(email)) WHERE email IS NOT NULL;

-- identity_suggestion
CREATE TABLE identity_suggestion (
    suggestion_id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_observation_id   UUID NOT NULL REFERENCES identity_observation(observation_id),
    target_observation_id   UUID NOT NULL REFERENCES identity_observation(observation_id),
    match_reason            VARCHAR(100) NOT NULL, -- 'exact_email', 'name_similarity', 'manual'
    confidence              REAL NOT NULL,
    status                  VARCHAR(20) NOT NULL DEFAULT 'pending', -- 'pending', 'approved', 'rejected'
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_suggestion_status ON identity_suggestion(status);

-- audit_log
CREATE TABLE audit_log (
    audit_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ts              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actor_type      VARCHAR(20) NOT NULL, -- 'system', 'admin', 'webhook'
    actor_id        VARCHAR(100),
    event_type      VARCHAR(100) NOT NULL,
    target_type     VARCHAR(100),
    target_id       VARCHAR(100),
    severity        VARCHAR(10) NOT NULL DEFAULT 'info', -- 'debug', 'info', 'warn', 'error'
    correlation_id  VARCHAR(100),
    redacted_payload JSONB,
    checksum        VARCHAR(64)
);

CREATE INDEX idx_audit_ts ON audit_log(ts DESC);
CREATE INDEX idx_audit_event_type ON audit_log(event_type, ts DESC);
CREATE INDEX idx_audit_actor ON audit_log(actor_type, actor_id);
CREATE INDEX idx_audit_target ON audit_log(target_type, target_id);

-- relay_event
CREATE TABLE relay_event (
    event_id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    platform            VARCHAR(10) NOT NULL,
    source_event_id     VARCHAR(100) NOT NULL,
    pair_id             VARCHAR(100),
    source_channel_id   VARCHAR(100),
    source_user_id      VARCHAR(100),
    status              relay_status_enum NOT NULL DEFAULT 'pending',
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    last_error          TEXT,
    next_retry_at       TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(platform, source_event_id)
);

CREATE INDEX idx_relay_event_status ON relay_event(status, next_retry_at) WHERE status IN ('pending', 'failed');
CREATE INDEX idx_relay_event_pair ON relay_event(pair_id, created_at DESC);

-- oauth_tokens (encrypted at rest)
CREATE TABLE oauth_tokens (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    platform        VARCHAR(10) NOT NULL, -- 'slack' or 'teams'
    scope_set       TEXT NOT NULL,
    encrypted_token BYTEA NOT NULL,       -- AES-256-GCM encrypted
    token_type      VARCHAR(20) NOT NULL, -- 'bot_token', 'app_token', 'user_token'
    expires_at      TIMESTAMPTZ,
    rotated_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_oauth_tokens_platform ON oauth_tokens(platform, token_type);
```

### 5.2 Entity Relationship

```
channel_map 1──N message_map
channel_map 1──N relay_event

identity_observation N──1 identity_map (candidate_identity_id)
identity_observation N──N identity_observation (via identity_suggestion)
identity_suggestion.source_observation_id → identity_observation
identity_suggestion.target_observation_id → identity_observation

message_map N──1 message_map (parent_message_map_id, self-referencing)
```

---

## 6. Configuration & Secrets

### 6.1 Config source priority

1. Environment variables (highest)
2. YAML config file (`CONFIG_PATH`)
3. Defaults in code

### 6.2 Secrets abstraction

```python
class SecretStore(Protocol):
    async def get(self, name: str) -> str: ...
    async def set(self, name: str, value: str) -> None: ...

class AwsSecretsManagerStore(SecretStore): ...
class FileSecretStore(SecretStore):         # for local dev
class EnvSecretStore(SecretStore):          # fallback
```

### 6.3 Configuration schema (Pydantic model for validation)

```python
class DeploymentConfig(BaseModel):
    name: str
    mode: Literal["standard_slack", "enhanced_identity"]
    environment: Literal["pilot", "staging", "production"]

class SlackConfig(BaseModel):
    workspace_id: str
    app_id: str
    signing_secret_secret_name: str    # references secret store
    bot_token_secret_name: str
    sender_presentation: Literal["bot_header", "customized_sender"] = "bot_header"

class TeamsConfig(BaseModel):
    tenant_id: str
    app_id: str
    bot_id: str
    client_secret_secret_name: str
    bot_service_url: str = "https://smba.trafficmanager.net/amer/"

class IdentityConfig(BaseModel):
    default_policy: IdentityPolicyEnum = "display_fallback"
    allow_display_only: bool = True
    require_manual_approval_for_suggestions: bool = True

class ChannelPairConfig(BaseModel):
    pair_id: str
    slack_channel_id: str
    teams_team_id: str
    teams_channel_id: str
    direction: DirectionEnum = "bidirectional"
    identity_policy: IdentityPolicyEnum = "display_fallback"
    status: ChannelStatusEnum = "active"

class FeaturesConfig(BaseModel):
    public_channels: bool = True
    private_channels: bool = False
    threads: bool = True
    files: bool = False
    edits: bool = False
    deletes: bool = False
    reactions: bool = False
    slack_custom_sender: bool = False
    proxy_identity_mode: bool = False
    enterprise_identity_mode: bool = False

class RetentionConfig(BaseModel):
    audit_log_days: int = 365
    relay_event_days: int = 90
    identity_observation_days: int = 365

class BridgeConfig(BaseModel):
    deployment: DeploymentConfig
    slack: SlackConfig
    teams: TeamsConfig
    identity: IdentityConfig
    channels: list[ChannelPairConfig]
    features: FeaturesConfig
    retention: RetentionConfig
```

---

## 7. API Contracts

### 7.1 Slack Events API Subscription

| Event | Subscription | Handler |
|-------|-------------|---------|
| `message.channels` | Required | Relay to Teams |
| `message.groups` | Optional (v1.1) | Relay to Teams (private channels) |
| `app_mention` | Optional | Could be used for bot commands |
| `tokens_revoked` | Required | Alert on token revocation |

### 7.2 Slack ↔ Bridge Webhook Contract

```
POST /slack/webhook
Headers:
  X-Slack-Request-Timestamp: 1746800123
  X-Slack-Signature: v0=abc123...
Body:
  {
    "token": "verification_token",
    "team_id": "T123",
    "api_app_id": "A123",
    "event": {
      "type": "message",
      "channel": "C123",
      "user": "U123",
      "text": "Hello from Slack",
      "ts": "1746800123.000100",
      "thread_ts": "1746800100.000100",
      "event_ts": "1746800123.000100",
      "channel_type": "channel"
    },
    "type": "event_callback",
    "event_id": "Ev123ABC",
    "event_time": 1746800123
  }
Response: 200 OK
```

### 7.3 Teams Bot Framework Activity Contract

```
POST /teams/webhook
Headers:
  Authorization: Bearer <jwt>
Body: Bot Framework Activity JSON
  {
    "type": "message",
    "id": "12345",
    "timestamp": "2026-05-09T14:30:00Z",
    "serviceUrl": "https://smba.trafficmanager.net/amer/",
    "channelId": "msteams",
    "from": {
      "id": "29:1abc...",
      "name": "Jane Miller",
      "aadObjectId": "guid"
    },
    "conversation": {
      "id": "19:xyz@thread.tacv2",
      "conversationType": "channel"
    },
    "channelData": {
      "teamsChannelId": "19:xyz@thread.tacv2",
      "teamsTeamId": "19:team@thread.tacv2",
      "tenant": {"id": "tenant-guid"}
    },
    "text": "Hello from Teams",
    "entities": [
      {"type": "mention", "mentioned": {"id": "29:user", "name": "Omar Shah"}, "text": "<at>Omar Shah</at>"}
    ]
  }
Response: 200 OK (or 201 with activity)
```

### 7.4 Admin API (JSON)

```
GET /admin/api/channels
Response:
  {
    "channels": [...],
    "total": 5,
    "page": 1
  }

POST /admin/api/identities
Request:
  {
    "display_name": "Jane Miller",
    "canonical_email": "jane@example.com",
    "slack_user_id": "U123",
    "teams_user_id": "29:guid",
    "status": "mapped"
  }
Response: 201 { "identity_id": "uuid", ... }

GET /admin/api/audit?event_type=unresolved_mention&since=2026-05-01
Response:
  {
    "events": [...],
    "total": 42,
    "page": 1
  }
```

---

## 8. Error Handling & Resilience

### 8.1 Error classification

| Error type | Examples | Behavior |
|------------|----------|----------|
| **Rejected** | Invalid signature, expired JWT, replay | Return 401/403, do not process |
| **Dropped** | Unmapped channel, disabled channel pair | 200 OK (ack), audit log entry |
| **Degraded** | Unmapped user, unmapped mention | Process with fallback (display-only / plain text) |
| **Retryable** | Slack/Teams API 429, 503, network timeout | Queue for retry with backoff |
| **Permanent** | 400 bad request, 404 channel not found, auth revoked | Dead-letter, alert operator |

### 8.2 API error responses

```json
// 401 Unauthorized — invalid signature
{
  "error": "invalid_signature",
  "detail": "Slack signature verification failed"
}

// 429 Too Many Requests — rate limited
{
  "error": "rate_limited",
  "retry_after": 30
}
```

### 8.3 Graceful degradation

The bridge must never crash on unexpected payloads. Unknown event types, malformed messages, and unexpected platform changes should be logged and dropped, not panic.

```python
try:
    await relay_engine.handle_event(event, db)
except UnknownEventType:
    logger.info("unknown_event_type", event_type=event.type)
    return Response(200)  # acknowledge, don't retry
except Exception:
    logger.exception("unhandled_relay_error")
    await db.rollback()
    return Response(200)  # acknowledge, let retry worker handle
```

---

## 9. Testing Strategy

### 9.1 Test layers

| Layer | Scope | Framework | Target |
|-------|-------|-----------|--------|
| Unit | Individual services, adapters, parsers | `pytest` | > 90% coverage |
| Integration | DB operations, adapter posting | `pytest` + testcontainers-postgres | All adapter paths |
| End-to-end | Full relay flow | `pytest` + docker-compose + fixture webhooks | Dev Harness Green criteria |
| Contract | API schema validation | `pytest` + schemathesis or manual fixtures | OpenAPI conformance |

### 9.2 Fixture-based testing

Use recorded webhook payloads as test fixtures. The `tests/fixtures/` directory contains:

```
tests/fixtures/
  slack/
    message_create.json
    message_thread_reply.json
    url_verification.json
    invalid_signature.json
  teams/
    message_activity.json
    mention_activity.json
    conversation_update.json
```

### 9.3 Sandbox smoke tests

Automated smoke test script that runs against live sandbox environments:

```python
async def test_smoke_slack_to_teams():
    # Post to Slack sandbox, poll Teams sandbox for relayed message
    # Assert sender attribution, message_map entry, and audit log
```

### 9.4 Dev Harness Green

The 11 criteria from PRD section 9 should each have an automated test.

---

## 10. CI/CD Pipeline

```
Git push → GitHub Actions
  │
  ├── 1. Lint: ruff, mypy (strict)
  ├── 2. Unit + integration tests (parallel)
  ├── 3. Build Docker image
  ├── 4. Image scan (Trivy / Docker Scout)
  ├── 5. Push to ECR (tag = git SHA + semver)
  │
  └── on tag push (v*):
       ├── 6. Deploy to staging (ECS rolling update)
       ├── 7. Smoke tests against staging
       └── 8. Manual approval → deploy to production
```

### Build artifacts

- Docker image: `ghcr.io/bitstorm-technologies/cross-platform-messaging-bridge:{tag}`
- SBOM (CycloneDX JSON)
- Image signature (Cosign)

### Release checklist

- [ ] All tests pass
- [ ] Image scan: no critical CVEs
- [ ] Schema migration tested (forward + rollback)
- [ ] Runbook steps verified (install, token rotation, smoke test)
- [ ] CHANGELOG updated
- [ ] Signed image pushed

---

## 11. Observability

### 11.1 Structured logging

```python
logger = structlog.get_logger()

# Example relay event log
logger.info(
    "relay_success",
    correlation_id=str(uuid4()),
    source_platform="slack",
    dest_platform="teams",
    pair_id="dev-main",
    source_message_id="1746800123.000100",
    dest_message_id="msg-guid",
    latency_ms=234,
    sender_status="mapped",
    mention_count=1,
    unmapped_mention_count=0,
)
# Message body is NOT included in logs by default
```

### 11.2 Metrics (Prometheus)

```
bridge_relay_total{status="success|fail|dropped", direction="slack_to_teams|teams_to_slack"}     counter
bridge_relay_latency_seconds{direction="slack_to_teams|teams_to_slack"}                           histogram
bridge_queue_depth                                                                                 gauge
bridge_dead_letter_count                                                                           gauge
bridge_unresolved_identities_total                                                                 gauge
bridge_unresolved_mentions_total                                                                   gauge
bridge_api_errors_total{endpoint, status_code}                                                     counter
bridge_token_refresh_failures_total{platform}                                                      counter
bridge_db_pool_available                                                                           gauge
```

### 11.3 Health endpoints

```
GET /health/live     → 200 { "status": "ok" }
GET /health/ready    → 200 { "status": "ok", "checks": {
                           "database": "ok",
                           "slack": "ok",
                           "teams": "ok",
                           "secret_store": "ok"
                       }}
GET /metrics         → Prometheus text format
GET /version         → { "version": "1.0.0", "git_sha": "abc123",
                           "schema_version": 1, "config_hash": "sha256:..." }
```

---

## 12. Security Design

### 12.1 Request authentication

Both ingress endpoints implement verification before any business logic runs.

```
MIDDLEWARE ORDER:
  1. CORS (admin routes only)
  2. Request logging (correlation ID)
  3. Platform auth (signature/JWT verification)
  4. Rate limiting (per-endpoint)
  5. Body parsing
  6. Route handler
```

### 12.2 Data protection

| Data | Storage | Encryption |
|------|---------|------------|
| Slack bot token | Secrets Manager | KMS (AWS managed key) |
| Teams app secret | Secrets Manager | KMS |
| DB connection string | Secrets Manager | KMS |
| OAuth tokens (DB) | `oauth_tokens` table | AES-256-GCM (per-deployment key from KMS) |
| Message content | Never stored | N/A |
| Audit log payloads | `audit_log.redacted_payload` | Message content stripped before storage |

### 12.3 Session management (admin UI)

- JWT stored in `HttpOnly`, `Secure`, `SameSite=Lax` cookie
- Short-lived (15 min), rotated on use
- Refresh via opaque refresh token in separate cookie
- No local storage, no client-side token handling

### 12.4 RBAC model

```
Role: operator
  Permissions:
    - channels:read, channels:write
    - identities:read, identities:write
    - mentions:read
    - audit:read
    - health:read
    - config:read

Role: viewer
  Permissions:
    - channels:read
    - identities:read
    - mentions:read
    - audit:read
    - health:read
    - config:read
```

---

## 13. Migration Strategy

### 13.1 Alembic migrations

One migration directory, versioned with sequential revision IDs. Migrations run on startup via:

```python
async def run_migrations(db_url: str):
    async with create_async_engine(db_url).connect() as conn:
        await conn.run_sync(alembic_cfg.upgrade, "head")
```

### 13.2 Rollback support

Each migration must have a `downgrade()` function. For the pilot, manual rollback is acceptable. Production will adopt blue-green deploy to avoid schema reversals.

### 13.3 Initial migration

The first migration creates all v1 core tables. Future migrations add optional tables (`file_metadata`, `reaction_map`, etc.) behind feature flags.

---

## 14. Directory Structure

```
cross-platform-messaging-bridge/
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/
├── config.example.yaml
├── secrets.example.yaml
├── README.md
├── SYSTEM_DESIGN.md              # this file
├── CrossPlatformMessagingBridge.md  # PRD (symlink or copy)
│
├── src/
│   └── bridge/
│       ├── __init__.py
│       ├── main.py               # FastAPI app factory + lifespan
│       ├── config.py             # Config loading + Pydantic models
│       ├── secrets.py            # SecretStore abstraction
│       ├── db.py                 # Async SQLAlchemy engine + session
│       │
│       ├── ingress/
│       │   ├── __init__.py
│       │   ├── slack_webhook.py  # Signature verification + event dispatch
│       │   └── teams_webhook.py  # Bot Framework activity handler
│       │
│       ├── engine/
│       │   ├── __init__.py
│       │   ├── relay.py          # RelayEngine (core orchestrator)
│       │   ├── models.py         # Internal event model dataclasses
│       │   └── dedupe.py         # Deduplication + loop prevention logic
│       │
│       ├── adapters/
│       │   ├── __init__.py
│       │   ├── base.py           # Adapter Protocol/ABC
│       │   ├── slack_adapter.py  # Slack Web API client wrapper
│       │   └── teams_adapter.py  # Teams Bot Framework client wrapper
│       │
│       ├── identity/
│       │   ├── __init__.py
│       │   ├── resolver.py       # Identity resolution + matching
│       │   ├── observation.py    # Identity observation recording
│       │   └── mentions.py       # Mention parse + translate
│       │
│       ├── presentation/
│       │   ├── __init__.py
│       │   ├── renderer.py       # Message rendering (bot-header mode)
│       │   └── format.py         # Markdown/mrkdwn format conversion
│       │
│       ├── admin/
│       │   ├── __init__.py
│       │   ├── router.py         # FastAPI router for /admin/*
│       │   ├── api.py            # JSON API endpoints
│       │   ├── auth.py           # OAuth flow + session management
│       │   ├── templates/        # Jinja2 templates
│       │   │   ├── base.html
│       │   │   ├── dashboard.html
│       │   │   ├── channels/
│       │   │   ├── identities/
│       │   │   ├── mentions.html
│       │   │   ├── audit.html
│       │   │   ├── health.html
│       │   │   └── config.html
│       │   └── static/
│       │       └── admin.css     # minimal styles
│       │
│       ├── audit/
│       │   ├── __init__.py
│       │   └── logger.py         # Audit service
│       │
│       └── workers/
│           ├── __init__.py
│           ├── retry.py          # Retry worker (asyncio task)
│           └── cleanup.py        # Retention cleanup worker
│
├── tests/
│   ├── conftest.py               # Fixtures: test DB, test client, mock adapters
│   ├── fixtures/
│   │   ├── slack/
│   │   └── teams/
│   ├── unit/
│   │   ├── test_ingress.py
│   │   ├── test_relay_engine.py
│   │   ├── test_identity_resolver.py
│   │   ├── test_mention_translator.py
│   │   ├── test_format_converter.py
│   │   └── test_presentation.py
│   ├── integration/
│   │   ├── test_slack_adapter.py
│   │   ├── test_teams_adapter.py
│   │   ├── test_audit_service.py
│   │   └── test_retry_worker.py
│   └── e2e/
│       ├── test_slack_to_teams.py
│       ├── test_teams_to_slack.py
│       └── test_loop_prevention.py
│
├── terraform/
│   ├── main.tf
│   ├── ecs.tf
│   ├── rds.tf
│   ├── secrets.tf
│   ├── networking.tf
│   ├── variables.tf
│   └── outputs.tf
│
└── runbooks/
    ├── install.md
    ├── slack-setup.md
    ├── teams-setup.md
    ├── sandbox.md
    ├── channel-pair.md
    ├── identity-mapping.md
    ├── csv-import-export.md
    ├── token-rotation.md
    ├── smoke-test.md
    ├── failed-relay-triage.md
    ├── dead-letter-replay.md
    ├── user-offboarding.md
    ├── incident-response.md
    └── client-handoff.md
```

---

## 15. Sequence Diagrams

### 15.1 Slack → Teams (happy path)

```
Slack           Bridge Ingress    Relay Engine     Identity Svc    Presentation    Teams Adapter      Postgres
  │                   │                │                │               │               │                │
  │ POST event        │                │                │               │               │                │
  │───────────────────►                │                │               │               │                │
  │                   │ verify sig     │                │               │               │                │
  │                   │───────────────►                │               │               │                │
  │                   │                │ dedupe         │               │               │  SELECT        │
  │                   │                │───────────────────────────────────────────────────────────────►
  │                   │                │ resolve channel│               │               │  SELECT        │
  │                   │                │───────────────────────────────────────────────────────────────►
  │                   │                │ resolve identity               │               │                │
  │                   │                │───────────────►                │               │                │
  │                   │                │                │ lookup/record │               │  SELECT/INSERT │
  │                   │                │                │───────────────────────────────────────────────►
  │                   │                │                │◄──────────────│               │                │
  │                   │                │◄───────────────│               │               │                │
  │                   │                │ translate mentions             │               │                │
  │                   │                │───────────────►                │               │                │
  │                   │                │ render msg     │               │               │                │
  │                   │                │───────────────────────────────►               │                │
  │                   │                │◄──────────────────────────────│               │                │
  │                   │                │ post to Teams  │               │               │                │
  │                   │                │──────────────────────────────────────────────►                │
  │                   │                │◄─────────────────────────────────────────────│                │
  │                   │                │ record mapping │               │               │  INSERT        │
  │                   │                │───────────────────────────────────────────────────────────────►
  │                   │                │ audit log      │               │               │  INSERT        │
  │                   │                │───────────────────────────────────────────────────────────────►
  │  200 OK           │                │                │               │               │                │
  │◄───────────────────                │                │               │               │                │
```

### 15.2 Loop prevention

```
Slack           Bridge Ingress    Relay Engine     Message Map
  │                   │                │                │
  │ message event     │                │                │
  │───────────────────►                │                │
  │                   │ verify         │                │
  │                   │───────────────►                │
  │                   │                │ Check: is sender == bridge bot?
  │                   │                │─────────────────────► YES → DROP
  │                   │                │                │
  │                   │                │ Check: does source message_id exist
  │                   │                │   as dest_message_id in message_map?
  │                   │                │─────────────────────────────────────► YES → DROP
  │                   │                │                │
  │                   │                │ Check: does content_hash match
  │                   │                │   within last 5 minutes?
  │                   │                │─────────────────────────────────────► YES → DROP
  │                   │                │                │
  │  200 OK (noop)    │                │                │
  │◄───────────────────                │                │
```

### 15.3 Retry flow

```
Retry Worker (bg task)    Postgres            Relay Engine         Teams Adapter
        │                    │                     │                    │
        │ poll (every 5s)    │                     │                    │
        │ SELECT failed events                    │                    │
        │ FOR UPDATE SKIP LOCKED                  │                    │
        │────────────────────►                     │                    │
        │◄────────────────────│                    │                    │
        │                    │                     │                    │
        │ for each failed event:                   │                    │
        │ UPDATE status=processing                 │                    │
        │────────────────────►                     │                    │
        │                    │    retry relay      │                    │
        │─────────────────────────────────────────►                    │
        │                    │                     │ post to Teams      │
        │                    │                     │───────────────────►
        │                    │                     │ ◄── 200 OK ───────│
        │                    │                     │                    │
        │                    │ UPDATE status=completed                  │
        │────────────────────►                     │                    │
        │                    │                     │                    │
        │ (on failure: UPDATE next_retry_at=backoff(attempt+1))        │
        │ (on MAX_RETRIES: UPDATE status=dead_lettered)                │
```

---

## 16. Open Design Questions (for engineering review)

| # | Question | Decision needed by | Proposed answer |
|---|----------|-------------------|-----------------|
| 1 | Thread parent reconciliation — if a thread reply arrives before the parent message has been relayed, queue the reply or drop? | Phase 1 | Queue the reply; poll for parent resolution in `message_map` with 5-min timeout, then dead-letter if parent never arrives |
| 2 | Should the bridge buffer and batch outbound API calls to stay under Slack/Teams rate limits? | Phase 1 | No batching for v1. Single-tenant volume is low. Rate-limit errors trigger natural backoff. Add batching in Phase 3 if needed. |
| 3 | Admin UI OIDC provider — Google Workspace only, or pluggable (Azure AD, Okta)? | Phase 1 | Pluggable via standard OIDC discovery URL in config. Default for BitStorm is Google Workspace. |
| 4 | Should the bridge emit webhook retries back to source platforms (200 vs 500)? | Phase 0 | Always return 200 after successful ingress verification. Source platforms SHOULD NOT retry. Internal retries are the bridge's responsibility. |
| 5 | How to handle Slack's 3-second acknowledgment timeout? | Phase 0 | Verify signature and spawn background task immediately (< 50ms), return 200. All processing happens async. |
| 6 | Message ordering guarantees? | Phase 1 | Best-effort ordering within a thread (via `created_at` timestamps). No total ordering across channels. Document as a known limitation. |
| 7 | Should the bridge support message send on behalf of a user (Teams delegated permissions)? | Deferred | No. v1 messages are always posted as the bridge bot. Delegated permissions require user consent flow — Phase 4. |

---

## 17. Appendix: Key Type Definitions

```python
# src/bridge/engine/models.py

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID
from datetime import datetime

class Platform(StrEnum):
    SLACK = "slack"
    TEAMS = "teams"

class Direction(StrEnum):
    BIDIRECTIONAL = "bidirectional"
    SLACK_TO_TEAMS = "slack_to_teams"
    TEAMS_TO_SLACK = "teams_to_slack"

class IdentityStatus(StrEnum):
    UNRESOLVED = "unresolved"
    SUGGESTED = "suggested"
    MAPPED = "mapped"
    DISPLAY_ONLY = "display_only"
    CONFLICT = "conflict"
    SUSPENDED = "suspended"

class IdentityPolicy(StrEnum):
    DISPLAY_FALLBACK = "display_fallback"
    REQUIRE_MAPPING_FOR_MENTIONS = "require_mapping_for_mentions"
    STRICT_MAPPED_ONLY = "strict_mapped_only"
    DISABLED = "disabled"

@dataclass
class Mention:
    platform: Platform
    mentioned_user_id: str
    mentioned_display_name: str
    raw_text: str
    is_mapped: bool

@dataclass
class Attachment:
    url: str
    filename: str
    mime_type: str
    size_bytes: int

@dataclass
class Identity:
    identity_id: UUID | None
    status: IdentityStatus
    display_name: str
    canonical_email: str | None
    slack_user_id: str | None
    teams_user_id: str | None
    source_platform: Platform | None
    candidates: list[UUID] = field(default_factory=list)

@dataclass
class RenderedMessage:
    body: str
    thread_ts: str | None = None          # Slack
    thread_parent: str | None = None       # Teams conversation ID
    blocks: list[dict] | None = None       # Slack Block Kit
    attachments: list[dict] | None = None  # Teams adaptive cards/attachments
    metadata: dict = field(default_factory=dict)  # Internal bridge metadata
```