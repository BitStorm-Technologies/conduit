# Conduit — User Stories

**Project:** Conduit (a.k.a. BitStorm Bridge in the PRD)
**Source documents:** [`CrossPlatformMessagingBridge.md`](./CrossPlatformMessagingBridge.md) (PRD v0.3), [`SYSTEM_DESIGN.md`](./SYSTEM_DESIGN.md) (Design v0.1)
**Owner:** Joe Harkins / BitStorm Technologies
**Status:** Draft — derived from PRD + Design; not yet groomed with engineering

---

## How to read this document

Each story uses the **INVEST** shape (Independent, Negotiable, Valuable, Estimable, Small, Testable):

```text
### Story N.M — Short title
As a   <persona>
I want <capability>
so that <outcome>

Acceptance criteria:
- Given … When … Then …
- …

Depends on: <story IDs, if any>
Size:  S | M | L      (S ≈ ≤2 days, M ≈ ≤1 week, L ≈ multi-week)
Notes: optional clarifications, design risks, or pushback on the source docs
```

Stories are grouped into **epics** that mirror the PRD's phases. The phases are dependent — Phase 0 cannot start until Phase -1 has produced a working app-install path on both platforms — but inside a phase, stories are typically parallelisable unless `Depends on` says otherwise.

The sequence below **is the critical development path**: Phase -1 → Phase 0 → Phase 1 → Phase 2 → Phase 3. Phase 4 (Enhanced Identity Mode) is demand-driven and is captured here only as a backlog placeholder.

---

## Personas

| Persona | Description |
|---|---|
| **Conduit Engineer** | BitStorm developer building and maintaining Conduit itself. |
| **Conduit Operator** | Admin running a per-deployment install. For the pilot this is a BitStorm employee; in a client-managed deployment it is the client's ops person. |
| **Slack End User** | A person on the Slack-side organization who sends/receives messages in a bridged channel. |
| **Teams End User** | A person on the Teams-side organization who sends/receives messages in a bridged channel. |
| **Security Reviewer** | Internal or client-side reviewer auditing the deployment against SOC2-aligned controls. |
| **Pilot Stakeholder** | BitStorm leadership / pilot client leadership tracking program progress. |

The pilot uses **BitStorm-owned M365 and Slack tenants** for sandbox work. DSI ↔ DevHouse is the eventual production target; DSI is DevHouse's parent company. Stories therefore say "the Slack workspace" / "the Teams tenant" rather than "DSI" / "DevHouse".

---

## Cross-cutting acceptance gates

Every story below inherits these gates implicitly. They are restated here so reviewers can mark them on individual PRs:

- **Tests.** Unit + integration tests covering the new code path; e2e/sandbox test if the story changes the relay behaviour observed by an end user.
- **Audit.** New decision points (drop, degrade, fail, succeed) emit `audit_log` entries with the appropriate `event_type`.
- **Logs.** Structured logs include `correlation_id`, source platform, destination platform, `pair_id`, and outcome — never raw message content, tokens, or secrets.
- **Metrics.** New error/queue/latency surfaces increment the relevant Prometheus metric defined in `SYSTEM_DESIGN.md` §11.2.
- **Migrations.** Schema changes are Alembic migrations with both `upgrade()` and `downgrade()`.
- **Docs.** If the story changes operator-visible behaviour, the relevant runbook in `runbooks/` is updated in the same PR.

---

## Epic -1 — Sandbox & API Validation

**Goal:** prove the platform shape end to end before writing production code. This is the riskiest phase because both vendors' install models, scopes, and event semantics can invalidate the design.

**Exit:** a developer can demonstrate a Slack message arriving at a Conduit ingress endpoint and a Teams message arriving at a Conduit ingress endpoint, both authenticated, and Conduit can post back into both platforms as the bridge bot. The chosen Teams SDK is locked in writing.

---

### Story -1.1 — Repo scaffold

As a Conduit Engineer
I want a runnable Python project skeleton
so that subsequent stories can land code without re-arguing layout.

Acceptance criteria:
- Given the repo at `bitstorm/conduit`, When I run `uv sync && uv run uvicorn bridge.main:app --reload`, Then the FastAPI app starts on port 8080 with `/health/live` returning 200.
- Given the repo, When I run `docker compose up`, Then a Postgres container and the bridge container come up healthy and `/health/ready` reports `database: ok`.
- Given the repo, When I run `uv run alembic upgrade head` against the dev DB, Then it succeeds with no tables (placeholder migration only).
- Given the repo, When I run `uv run ruff check . && uv run mypy src/`, Then both pass.

Depends on: none.
Size: S.
Notes: Lay out per `SYSTEM_DESIGN.md` §14. `uv` is the package manager (consistent with `claims-copilot-api`, `pdf-extraction`). Do not introduce Poetry or Hatch.

---

### Story -1.2 — Stand up the Slack sandbox workspace

As a Conduit Engineer
I want a dedicated Slack workspace `bitstorm-bridge-standard-sandbox` with channels `#bridge-dev` and `#bridge-noise`
so that all Phase -1 / Phase 0 testing happens off production Slack.

Acceptance criteria:
- Given a fresh Slack account, When the workspace is created, Then it is **a standard (non-Enterprise Grid) workspace** and is owned by a BitStorm-controlled account.
- Given the workspace, When I list channels, Then `#bridge-dev` and `#bridge-noise` exist and at least two test users are members.
- Given the workspace, When credentials are stored, Then admin password and recovery email are filed in BitStorm's 1Password vault, not in the repo.

Depends on: none.
Size: S.

---

### Story -1.3 — Stand up the Teams developer tenant

As a Conduit Engineer
I want a Microsoft 365 developer tenant with a Team called "BitStorm Bridge Sandbox" containing channels `bridge-dev` and `bridge-noise`
so that all Phase -1 / Phase 0 Teams testing happens in an isolated environment.

Acceptance criteria:
- Given a Microsoft 365 Developer Program subscription, When the tenant is provisioned, Then it has at least 2 licensed test users with mailboxes.
- Given the tenant, When I open Teams, Then the team and the two channels exist and the test users can post.
- Given the tenant, When credentials are stored, Then global admin credentials are filed in 1Password.

Depends on: none.
Size: S.

---

### Story -1.4 — Spike: choose Teams SDK and ingress model

As a Conduit Engineer
I want a written decision on the Teams SDK and ingress model
so that Phase 0 doesn't start on a deprecated foundation.

Acceptance criteria:
- Given the spike timebox (≤ 5 working days), When I evaluate the candidates, Then I produce a written comparison covering at minimum:
  - Microsoft Bot Framework + `botframework-connector` (the SDK assumed by `SYSTEM_DESIGN.md` ADR-003).
  - Microsoft 365 Agents SDK (the rebranded successor; should be assumed to be the strategic direction by mid-2026 unless evidence shows otherwise).
  - Microsoft Graph `chatMessage` change notifications (rejected in ADR-003 but re-checked for completeness).
- Given the spike, When evaluation completes, Then the comparison includes: app-registration steps, ingress JWT/token verification path, outbound posting path, channel-level event support (RSC vs delegated vs application), library maintenance/EOL signals, and Python ecosystem support.
- Given the comparison, When the team decides, Then ADR-003 is **rewritten** with the chosen SDK, the rationale, and the deferred capabilities.
- Given the decision, When I run a smoke test, Then a manual message in `bridge-dev` reaches a local FastAPI handler with verified authentication, AND a smoke-test script can post a message into `bridge-dev` as the bridge bot.

Depends on: -1.3.
Size: M.
Notes: This is an explicit **pushback on the design doc**. ADR-003 was written before the spike. The spike is what should produce the ADR. The output of this story is a re-written ADR-003 plus a working hello-world Teams loop.

---

### Story -1.5 — Spike: Slack workspace install + outbound post

As a Conduit Engineer
I want to register a Slack app in the sandbox workspace and prove the OAuth install + outbound-post flow
so that Phase 0 can rely on a real bot token and verified signing secret.

Acceptance criteria:
- Given the Slack app config in the Slack API dashboard, When the app is created, Then it requests **only** the v1 scopes from PRD §15.1: `channels:read`, `channels:history`, `chat:write`, `users:read`, `users:read.email`, `team:read`. No `admin.*` scopes.
- Given the app, When an authorized workspace owner installs it via `/slack/install` → Slack OAuth → callback, Then a bot token is returned, the callback writes it to Secrets Manager (or the dev secret store), and the app is added to `#bridge-dev`.
- Given the bot token, When I run a smoke script, Then it posts "hello from Conduit" into `#bridge-dev` and the post appears in the Slack UI.
- Given an inbound `message.channels` event, When the Slack signature is valid, Then the local handler verifies the HMAC-SHA256 signature, enforces a 5-minute timestamp window, and acknowledges with 200.
- Given a tampered body, When it hits the handler, Then it is rejected with 401 and an audit-style log line.

Depends on: -1.1, -1.2.
Size: M.

---

### Story -1.6 — Permissions matrix documented

As a Conduit Operator
I want a per-platform permissions matrix
so that I can review the install scopes with a security reviewer before any production-adjacent install.

Acceptance criteria:
- Given the Phase -1 spikes, When I write `docs/permissions.md`, Then it lists every Slack scope and Microsoft permission Conduit requests, the v1 reason for each, and the deferred / removed scopes from PRD §15.
- Given the matrix, When a reviewer reads it, Then they can answer: "what can the bridge see?", "what can the bridge write?", "what is explicitly out of scope?".

Depends on: -1.4, -1.5.
Size: S.

---

### Story -1.7 — API capability matrix documented

As a Conduit Engineer
I want a written matrix of which v1.x features are actually supported by Slack and Teams APIs at the chosen scope level
so that we don't promise behaviour we can't ship.

Acceptance criteria:
- Given the PRD's Optional / v1.1 list (private channels, files, edits, deletes, reactions, threads, custom sender), When I write `docs/api-capability.md`, Then each row records: Slack support, Teams support, scope/permission required, edge cases, and recommended phase.
- Given the matrix, When the team disagrees with the PRD's phasing, Then the matrix carries the dissent and references the supporting Slack/Teams documentation.

Depends on: -1.4, -1.5.
Size: S.

---

### Story -1.8 — Phase -1 exit demo: "Dev Harness Green, level 0"

As a Pilot Stakeholder
I want a recorded demo proving both directions of the platform handshake
so that I can sign off on starting Phase 0.

Acceptance criteria:
- Given a fresh `docker compose up`, When I follow the demo runbook, Then I can:
  1. Send a message in Slack `#bridge-dev` and see it logged at the FastAPI ingress with a verified signature.
  2. Send a message in Teams `bridge-dev` and see it logged at the FastAPI ingress with a verified token.
  3. Run a CLI script that posts as the bridge bot into Slack `#bridge-dev`.
  4. Run a CLI script that posts as the bridge bot into Teams `bridge-dev`.
- Given the demo, When recorded, Then the recording, the runbook, and the rewritten ADR-003 are linked in the project README.

Depends on: -1.4, -1.5, -1.6, -1.7.
Size: S.

---

## Epic 0 — Standard Slack MVP (Slack → Teams, one direction)

**Goal:** prove the trust boundary, the data model, and the relay loop with the smallest possible surface — one channel, one direction, plain text only.

**Exit:** a Slack message in `#bridge-dev` reliably appears in Teams `bridge-dev` with sender attribution; the eleven Dev Harness Green criteria from PRD §9 are automated.

---

### Story 0.1 — Initial database schema

As a Conduit Engineer
I want all v1 core tables created via Alembic
so that subsequent stories can write rows instead of arguing over field shapes.

Acceptance criteria:
- Given the empty dev DB, When I run `alembic upgrade head`, Then the seven core tables from `SYSTEM_DESIGN.md` §5.1 exist with all enums, indexes, and constraints: `channel_map`, `message_map`, `identity_map`, `identity_observation`, `identity_suggestion`, `audit_log`, `relay_event`, `oauth_tokens`.
- Given the migration, When I run `alembic downgrade base`, Then all tables are removed cleanly.
- Given the schema, When the test suite seeds it, Then no `INSERT` is required to satisfy `NOT NULL` constraints that aren't actually NOT NULL semantically.

Depends on: -1.1.
Size: M.

---

### Story 0.2 — Configuration loader

As a Conduit Operator
I want Conduit to load a YAML config file plus secrets from a configurable backend
so that one image can be deployed against many configurations.

Acceptance criteria:
- Given a `config.yaml` matching the `BridgeConfig` Pydantic model in `SYSTEM_DESIGN.md` §6.3, When the app starts, Then the config is loaded, validated, and exposed as an immutable singleton.
- Given an invalid config (missing required field, unknown enum value, malformed YAML), When the app starts, Then it fails fast with a clear error pointing at the offending field; it does NOT start with partial config.
- Given `SECRETS_BACKEND=file|env|aws_secrets_manager`, When secret lookups happen, Then they are routed through a `SecretStore` Protocol with at least the `file` and `aws_secrets_manager` implementations.
- Given any config or secret, When logged, Then the value is redacted to its first/last 4 characters or omitted entirely.

Depends on: 0.1.
Size: M.

---

### Story 0.3 — Slack ingress with signature verification

As a Conduit Engineer
I want `/slack/webhook` to verify every inbound request
so that we cannot be tricked into relaying forged events.

Acceptance criteria:
- Given a valid Slack request, When it arrives, Then the HMAC-SHA256 signature is verified against the signing secret and the timestamp is within ±300 seconds.
- Given an invalid signature, When it arrives, Then the response is 401 with `event_type=signature_invalid` in `audit_log`.
- Given a stale timestamp (> 5 min), When it arrives, Then the response is 401 with `event_type=signature_invalid`.
- Given a Slack `url_verification` challenge, When it arrives, Then the handler responds with the challenge value in ≤ 100ms.
- Given a duplicate `event_id`, When it arrives, Then the second request is acknowledged 200 but no relay occurs.

Depends on: 0.2.
Size: M.

---

### Story 0.4 — Ack-then-process pattern via `relay_event` outbox

As a Conduit Engineer
I want the ingress endpoint to ack within Slack's 3-second budget by writing to `relay_event` and returning, with a worker doing the relay
so that processing latency cannot cause Slack to retry.

Acceptance criteria:
- Given a verified Slack event, When the handler completes, Then it has INSERTed a row into `relay_event` with `status='pending'` and returned 200 in ≤ 200ms p95 in local tests.
- Given an `INSERT` that violates the `(platform, source_event_id)` unique constraint, When it occurs, Then the handler swallows the conflict, returns 200, and increments a `bridge_dedupe_total` counter.
- Given the worker, When it polls, Then it uses `SELECT … FOR UPDATE SKIP LOCKED` so multiple replicas can run safely.

Depends on: 0.3.
Size: M.
Notes: This is an explicit **pushback on `SYSTEM_DESIGN.md` §4.1**, which uses FastAPI `BackgroundTasks` for relay dispatch. `BackgroundTasks` runs after the response on the same event loop and can be starved or lost on a crash. The outbox-with-worker pattern is the correct contract for "Slack must not retry, but processing may take seconds." `BackgroundTasks` may still be used for fire-and-forget non-critical side effects (e.g. pushing a metric), but not for the relay itself.

---

### Story 0.5 — Relay engine: deduplication and channel resolution

As a Conduit Engineer
I want the relay engine to resolve a Slack event into a `channel_map` row, dropping unmapped or paused channels
so that we never post into Teams channels we weren't told to.

Acceptance criteria:
- Given a Slack `message.channels` event for a `slack_channel_id` not present in `channel_map`, When the engine processes it, Then it writes an `unmapped_channel` audit row, marks the `relay_event` as `completed` (intentionally dropped, not failed), and posts nothing.
- Given a `channel_map` row with `status='paused'`, When the engine processes a matching event, Then it writes an `event_dropped` audit row with `reason='paused'` and posts nothing.
- Given a `channel_map` row with `direction='teams_to_slack'`, When a Slack event for that pair arrives, Then it is dropped (wrong direction) with an `event_dropped` audit row.

Depends on: 0.1, 0.4.
Size: S.

---

### Story 0.6 — Identity service: observation upsert (Phase 0 subset)

As a Conduit Engineer
I want every relayed event to upsert an `identity_observation` for the source user
so that operators have a populated identity backlog when the admin UI lands in Phase 1.

Acceptance criteria:
- Given a Slack message from a previously unseen `slack_user_id`, When the relay engine processes it, Then a row is inserted into `identity_observation` with platform, platform_user_id, email (if available via `users:read.email`), display_name, avatar URL hash, and `first_seen_at = last_seen_at = now()`.
- Given a subsequent message from the same user, When processed, Then `last_seen_at` is updated and no duplicate row is created.
- Given a missing email scope or a user with hidden email, When observed, Then the row is still created with `email = NULL` and a structured log warning is emitted.

Depends on: 0.1, 0.5.
Size: S.

---

### Story 0.7 — Presentation service: bot-header rendering

As a Slack End User reading a relayed message in Teams
I want the originating sender's name, email, and source platform to be visible at the top of the message
so that I know who actually said it, even though the bot is the technical author.

Acceptance criteria:
- Given a relay event with a known sender, When the message is rendered for Teams, Then the rendered body matches the PRD §11.5 example: `**Jane Miller via Slack**\n jane@devhouse.example\n\n <message text>`.
- Given a sender with `status='display_only'` (no email), When rendered, Then the email line is omitted but the name and source platform are still present.
- Given a sender with status `unresolved`, When rendered, Then attribution still shows name + source platform (degrade gracefully).

Depends on: 0.6.
Size: S.

---

### Story 0.8 — Teams adapter: outbound `chat.postMessage` equivalent

As a Conduit Engineer
I want a `TeamsAdapter.post_message(channel, rendered) -> dest_message_id` API
so that the relay engine has a single seam to post into Teams.

Acceptance criteria:
- Given a `RenderedMessage` and a `channel_map` row, When `post_message` is called, Then a message appears in the target Teams channel authored by the bridge bot.
- Given a transient error (HTTP 429 or 5xx), When raised, Then the adapter raises `TransientError` (not a generic `Exception`) so the worker can backoff.
- Given a permanent error (HTTP 400/401/404), When raised, Then the adapter raises `PermanentError` and includes the platform error code in the exception payload for audit.
- Given the adapter, When it returns, Then `dest_message_id` is the durable identifier for the new message — not a transient activity ID.

Depends on: -1.4 (decided SDK), 0.7.
Size: M.
Notes: The "durable Teams message ID" is non-trivial and should be locked down by the spike in -1.4. If the chosen SDK only returns activity IDs, this story expands to include reading back the `chatMessage.id`.

---

### Story 0.9 — `message_map` persistence + content-hash dedupe

As a Conduit Engineer
I want every successful relay to record both endpoints in `message_map`, indexed by content hash
so that thread mapping (Phase 1) and loop prevention work.

Acceptance criteria:
- Given a successful relay, When the adapter returns a `dest_message_id`, Then a `message_map` row is inserted with `pair_id`, source platform, source_channel_id, source_message_id, dest_channel_id, dest_message_id, `content_hash = sha256(content_text)`, and `created_at = now()`.
- Given the row, When `idx_message_map_source` and `idx_message_map_dest` are queried by either side, Then the row is returned in O(log n).

Depends on: 0.5, 0.8.
Size: S.

---

### Story 0.10 — Loop prevention

As a Slack or Teams End User
I want messages posted by the bridge bot to never themselves be relayed
so that one message does not become an infinite stream.

Acceptance criteria:
- Given a Slack `message.channels` event whose `bot_id` matches the Conduit Slack app's bot ID, When the engine processes it, Then it is dropped with audit `event_dropped, reason='self_authored'`.
- Given a Slack event where `event.user == self.bot_user_id` AND `bot_id` is unset (an app-as-user post), When processed, Then it is also dropped with the same audit reason.
- Given an event whose `source_message_id` already appears as a `dest_message_id` in `message_map`, When processed, Then it is dropped with audit `event_dropped, reason='already_relayed_destination'`.
- Given an event whose `content_hash` matches a `message_map` row created within the last 5 minutes for the same `pair_id`, When processed, Then it is dropped with audit `event_dropped, reason='content_hash_recent'`.
- Given the four checks above, When run together against a synthetic loop scenario in the e2e suite, Then no message is duplicated and no infinite relay occurs.

Depends on: 0.9.
Size: M.
Notes: This is an explicit **pushback on `SYSTEM_DESIGN.md` §4.2**, which loop-prevents only on `event.bot_id == self_bot_id`. Slack also delivers events as `event.user` for app-authored posts depending on subtype. Both must be filtered.

---

### Story 0.11 — Audit log service

As a Security Reviewer
I want an append-only audit log of every decision the relay engine makes
so that I can answer "what did Conduit do, when, and why?".

Acceptance criteria:
- Given any relay outcome (success, failure, dropped, degraded), When it occurs, Then a single `audit_log` row is written with `event_type` from the enum in `SYSTEM_DESIGN.md` §4.8, `correlation_id`, `actor_type`, `actor_id`, `target_type`, `target_id`, `severity`, redacted payload, and a SHA-256 checksum of the payload.
- Given the redacted payload, When inspected, Then it contains structural fields (channel IDs, mention counts, error codes) but never raw message text or tokens.
- Given any operator mutation in Phase 1+, When committed, Then the same audit table records `actor_type='admin'` with the operator's email.

Depends on: 0.5.
Size: S.

---

### Story 0.12 — Retry worker (skeleton)

As a Conduit Engineer
I want a background task that polls `relay_event` for failed and pending rows and re-runs them with exponential backoff
so that a transient Teams API outage does not lose messages.

Acceptance criteria:
- Given the worker is started in FastAPI's `lifespan`, When the app starts, Then the worker logs `worker_started` and begins polling every 5 seconds.
- Given a `relay_event` row with `status='failed'` and `next_retry_at <= now()` and `attempt_count < 6`, When the worker picks it up, Then the row is locked via `FOR UPDATE SKIP LOCKED`, the relay is re-run, and on success `status` becomes `completed`.
- Given a row that has reached `attempt_count = 6`, When the worker observes another failure, Then `status` becomes `dead_lettered`, an alert-severity audit row is written, and the row stops being retried.
- Given the worker, When app shutdown is signalled, Then the worker drains in-flight work and exits within 30 seconds.

Depends on: 0.4, 0.8.
Size: M.

---

### Story 0.13 — Docker Compose dev profile

As a Conduit Engineer
I want a one-command local environment
so that any team member can recreate Dev Harness Green from a fresh clone.

Acceptance criteria:
- Given a fresh clone, When I run `docker compose up`, Then I get the bridge container, Postgres, a local secret-file volume, and a Cloudflare tunnel printing a public ingress URL.
- Given the public URL, When I paste it into the Slack app's Events API and Teams app endpoint, Then both ingress endpoints accept events.
- Given the compose file, When `secrets.dev.yaml` is missing, Then the bridge container fails at startup with a message pointing at `secrets.example.yaml`.

Depends on: 0.3, -1.4.
Size: S.

---

### Story 0.14 — Phase 0 e2e: "Dev Harness Green"

As a Pilot Stakeholder
I want every one of the eleven Dev Harness Green criteria from PRD §9.4 covered by an automated test
so that we cannot regress the floor of the product.

Acceptance criteria:
- Given the e2e harness, When run via `pytest tests/e2e/test_dev_harness_green.py`, Then **all eleven** criteria pass: Slack→Teams relay; (deferred: Teams→Slack — see Phase 1); ID persistence; duplicate-event dedupe; invalid-signature rejection; (Teams analogue deferred); unmapped channels dropped with audit; unmapped users in display-only; unmapped mentions plain text; restart preserves state; setup recreatable from instructions.
- Given the failing case in any of these, When CI runs, Then the build is red.

Depends on: 0.5, 0.6, 0.7, 0.8, 0.9, 0.10, 0.11, 0.12, 0.13.
Size: M.
Notes: Of the 11, two depend on Teams→Slack which lives in Phase 1. The Phase 0 harness asserts the 9 that are achievable here and includes `xfail` placeholders for the two that move to Phase 1.

---

## Epic 1 — Bidirectional Relay + Admin UI

**Goal:** make Conduit operationally usable. Both directions, threading, mention translation, and an operator UI good enough to run a pilot.

**Exit:** an operator can install Conduit into the sandbox, map a channel pair, and approve identity mappings entirely from the admin UI; threads survive both directions; unmapped mentions are visible and actionable.

---

### Story 1.1 — Teams ingress endpoint

As a Conduit Engineer
I want `/teams/webhook` to verify and ingest Teams activities
so that messages from Teams users can be relayed to Slack.

Acceptance criteria:
- Given a Teams activity request with a valid bearer token, When it arrives, Then the token is verified per the SDK chosen in -1.4 (issuer, audience, signature, expiry) and the activity is parsed.
- Given an invalid token, When it arrives, Then the response is 401 with `event_type=signature_invalid` in `audit_log`.
- Given a valid activity whose `id` is already in `relay_event`, When it arrives, Then it is acknowledged 200 with no second relay.
- Given a valid activity, When it is accepted, Then a row is INSERTed in `relay_event` with `status='pending'` and the handler returns ≤ 200ms p95.
- Given a `conversationUpdate` activity (member added / removed), When it arrives, Then it is logged but not relayed in v1; an `identity_observation` may be upserted.

Depends on: 0.4, -1.4.
Size: M.

---

### Story 1.2 — Teams → Slack relay flow

As a Teams End User
I want my channel messages to appear in the mapped Slack channel
so that the Slack-side org can collaborate without a Teams license.

Acceptance criteria:
- Given a verified Teams activity for a mapped channel pair, When the worker processes it, Then a Slack message is posted into the mapped Slack channel with bot-header attribution showing my Teams name, email (if available), and "via Teams".
- Given the same activity, When it is processed twice, Then only one Slack message exists (dedupe + loop prevention from 0.10 still applies).
- Given the activity, When relay succeeds, Then `message_map` is updated with the Teams `chatMessage.id` as `source_message_id` and the Slack `ts` as `dest_message_id`.

Depends on: 1.1, 0.7, 0.8 (analogue: Slack adapter `post_message`), 0.9, 0.10.
Size: M.

---

### Story 1.3 — Slack adapter: outbound `chat.postMessage`

As a Conduit Engineer
I want a `SlackAdapter.post_message(channel, rendered) -> dest_message_id` API
so that the relay engine has a single seam to post into Slack.

Acceptance criteria:
- Given a `RenderedMessage` and a `channel_map` row, When `post_message` is called, Then a message appears in the target Slack channel as the bridge bot.
- Given the bot has not been invited to the target channel, When `post_message` is called, Then the adapter raises `PermanentError` with `slack_error='not_in_channel'` and the operator UI can surface this in the channel pair's status.
- Given a transient `429` with `Retry-After`, When raised, Then the adapter respects the header in the backoff calculation rather than the default schedule.

Depends on: 0.7.
Size: M.

---

### Story 1.4 — Thread mapping (both directions)

As a Slack or Teams End User
I want a reply on one platform to land as a reply (not a top-level message) on the other
so that conversation threading survives the bridge.

Acceptance criteria:
- Given a Slack message with `thread_ts != ts`, When relayed to Teams, Then the destination message is posted as a reply in the matching Teams thread (using the `parent_message_map_id` link to the previously relayed parent).
- Given a Teams reply (activity with `replyToId` or thread parent), When relayed to Slack, Then the destination message is posted with `thread_ts` set to the parent's `ts`.
- Given a thread reply that arrives **before** its parent has been relayed, When processed, Then the relay is queued for up to 5 minutes polling for parent resolution; if the parent never arrives, the reply is dead-lettered with audit `event_type=relay_failure, reason='thread_parent_not_found'`.
- Given the message_map row for the parent, When the parent is later edited or deleted, Then the thread chain remains intact.

Depends on: 0.9, 1.2, 1.3.
Size: M.
Notes: Per design open question #1 in `SYSTEM_DESIGN.md` §16; the polling-with-timeout answer is encoded here.

---

### Story 1.5 — Slack mention parsing and translation

As a Slack End User
I want my `@Jane` to ping Jane in Teams when she's mapped, and to fall back to her plain-text name when she isn't
so that mention semantics are deterministic.

Acceptance criteria:
- Given a Slack mention `<@U123>` where `U123` maps to a Teams user via `identity_map`, When relayed, Then the destination Teams message uses the Teams native mention syntax (per the SDK from -1.4) AND a Teams `entities[]` mention block with the correct `aadObjectId` so Teams actually notifies the user.
- Given a Slack mention `<@U999>` with no mapping, When relayed, Then the destination shows the user's display name as plain text and an `unresolved_mention` audit row is written referencing the source message and the candidate Slack user.
- Given a Slack message with multiple mentions (mapped, unmapped, broadcast `<!here>`), When relayed, Then mapped users are mention-translated, unmapped users degrade to text, and broadcasts (`<!here>`, `<!channel>`) are degraded to plain text by default with no Teams broadcast equivalent.

Depends on: 0.6.
Size: M.

---

### Story 1.6 — Teams mention parsing and translation (use platform IDs, not display names)

As a Teams End User
I want my `@Omar` to ping Omar in Slack when he's mapped, and to fall back to plain text when he isn't
so that the same deterministic mention contract holds in reverse.

Acceptance criteria:
- Given a Teams activity with an `entities[]` mention containing `mentioned.id` and `mentioned.aadObjectId`, When relayed, Then the lookup against `identity_map` is keyed on `teams_user_id` (or `teams_aad_oid`), **not** on the rendered `<at>Display Name</at>` text.
- Given an `aadObjectId` that maps to a Slack user, When relayed, Then the Slack message contains `<@U…>` and Slack actually notifies that user.
- Given an `aadObjectId` with no mapping, When relayed, Then the destination Slack message uses the original display name as plain text and writes an `unresolved_mention` audit row.
- Given an `<at>` tag with no matching `entities[]` block (rare but possible from third-party Teams clients), When relayed, Then the mention degrades to plain text and a structured warning is logged.

Depends on: 0.6.
Size: M.
Notes: This is an explicit **pushback on `SYSTEM_DESIGN.md` §4.5**, which keys Teams→Slack mention translation on `identity_map.display_name == teams_name`. Display names are not unique and are mutable; using them as a join key will silently mis-route mentions. The fix is to drive translation from the Teams `entities[].mentioned.id` / `aadObjectId`. Update SYSTEM_DESIGN to match.

---

### Story 1.7 — Format conversion (Slack mrkdwn ↔ Teams markdown)

As a Slack or Teams End User
I want bold / italic / code / links / lists / blockquotes to survive the bridge
so that messages don't lose their structure.

Acceptance criteria:
- Given the conversion table in `SYSTEM_DESIGN.md` §4.6, When each pattern is round-tripped through the converter, Then bold, italic, strikethrough, inline code, code blocks, links, bullet lists, and blockquotes are preserved.
- Given an unsupported element (e.g. Slack Block Kit `actions` block), When relayed, Then the element is stripped, the visible text is preserved, and a `format_downgraded` info-level audit row is written.
- Given a malformed source (truncated code fence, unbalanced angle bracket), When converted, Then the converter does not raise; it emits the best-effort text and a debug log entry.

Depends on: 0.7.
Size: M.

---

### Story 1.8 — Identity matching: email-based suggestions

As a Conduit Operator
I want Conduit to surface candidate identity matches automatically based on email
so that I don't have to map every user by hand.

Acceptance criteria:
- Given two `identity_observation` rows on opposite platforms with case-insensitive equal emails, When the suggestion job runs, Then a single `identity_suggestion` row is created with `match_reason='exact_email'` and `confidence=1.0` and `status='pending'`.
- Given more than one observation matches an email on the opposite platform, When the suggestion job runs, Then no auto-mapping occurs; instead one `identity_suggestion` per candidate is created and the source identity is marked `conflict`.
- Given a config flag `identity.require_manual_approval_for_suggestions=true` (the default), When suggestions are produced, Then NO `identity_map` row is created until an operator approves.

Depends on: 0.6.
Size: S.

---

### Story 1.9 — Identity matching: display-name similarity (lower-confidence suggestion)

As a Conduit Operator
I want Conduit to suggest matches by display-name similarity when no email match exists
so that I can quickly resolve users whose emails differ across orgs.

Acceptance criteria:
- Given two observations with no email match but display-name similarity > 0.85 (e.g. via `rapidfuzz`), When the suggestion job runs, Then a suggestion is created with `match_reason='name_similarity'` and `confidence ≈ similarity score`.
- Given the suggestion list in the admin UI, When sorted, Then suggestions sort by confidence descending so the strongest signals appear first.

Depends on: 1.8.
Size: S.

---

### Story 1.10 — Identity status state machine

As a Conduit Operator
I want each `identity_map` row to have a single, well-defined status from `{unresolved, suggested, mapped, display_only, conflict, suspended}`
so that policy decisions are predictable.

Acceptance criteria:
- Given the matrix in PRD §11.2, When the relay engine encounters a sender, Then its rendering and mention behaviour matches the row exactly. Specifically: `mapped` → translate mentions; `display_only` → render attribution but never translate mentions; `suspended` → never translate mentions, and depending on channel policy, optionally drop messages.
- Given an admin transition (approve / map / mark display-only / suspend / restore), When committed, Then both `identity_map.status` is updated AND an `audit_log` row records the transition with the actor.

Depends on: 0.6, 1.8.
Size: M.

---

### Story 1.11 — Channel identity policy enforcement

As a Conduit Operator
I want each channel pair to carry an identity policy that controls relay strictness
so that high-trust channels can demand mapped senders while low-trust channels stay open.

Acceptance criteria:
- Given `identity_policy='display_fallback'` (default), When any sender posts, Then their message relays with bot-header attribution.
- Given `identity_policy='require_mapping_for_mentions'`, When a sender posts, Then the message relays but mentions translate only for mapped users (same as default for senders, stricter for mentions). Document the practical effect explicitly.
- Given `identity_policy='strict_mapped_only'`, When an unmapped sender posts, Then the message is queued in a "needs mapping" state; once mapped, the queued message is replayed; never relayed without mapping.
- Given `identity_policy='disabled'`, When any event arrives, Then it is dropped with audit `event_type=event_dropped, reason='channel_disabled'`.

Depends on: 1.10.
Size: M.

---

### Story 1.12 — Admin UI: authentication and session

As a Conduit Operator
I want to log in to the admin UI via my work IdP using OIDC + PKCE
so that no shared passwords or local accounts exist.

Acceptance criteria:
- Given an OIDC config (issuer URL, client ID, client secret), When I visit `/admin/`, Then I am redirected through OIDC, returned to `/admin/`, and given a signed JWT in an `HttpOnly; Secure; SameSite=Lax` cookie.
- Given my email is in the `operator_emails` config list, When I log in, Then I receive role `operator`; in the `viewer_emails` list, I receive role `viewer`; not in either list, I receive 403 with an audit row.
- Given an inactive session (15 min idle), When I refresh, Then I am asked to log in again.
- Given a state-changing POST without a CSRF token, When submitted, Then the request is rejected with 403.

Depends on: 0.2.
Size: M.

---

### Story 1.13 — Admin UI: channel pair list + create

As a Conduit Operator
I want to see and create channel pairs from the admin UI
so that I don't have to edit YAML to onboard a new channel.

Acceptance criteria:
- Given existing pairs, When I view `/admin/channels`, Then I see a sortable list with: Slack channel name + ID, Teams channel name + ID, direction, identity policy, status, last-relay-at, error count.
- Given the create form, When I pick a Slack channel and a Teams channel from searchable pickers (calling Slack `conversations.list` and the chosen Teams SDK channel discovery), Then I can save a new pair with direction and identity policy.
- Given the new pair, When I save, Then a `channel_pair_created` audit row is written and the pair is immediately active.
- Given a save error (Slack channel not visible, bot not in Teams team, etc.), When the error returns, Then the form shows the platform's error message verbatim and does NOT create the pair.

Depends on: 1.12, 1.3, 0.8.
Size: M.

---

### Story 1.14 — Admin UI: pause / resume / delete / smoke test

As a Conduit Operator
I want per-pair lifecycle controls
so that I can take a channel pair offline without redeploying.

Acceptance criteria:
- Given an active pair, When I click Pause, Then `status='paused'` and subsequent events are dropped with `event_dropped, reason='paused'`.
- Given a paused pair, When I click Resume, Then `status='active'` and relay resumes; **no backfill** of paused-period events occurs.
- Given a pair, When I click Delete, Then a confirm dialog warns that `message_map` rows remain (for thread continuity) but the `channel_map` row is soft-deleted (`status='deleted'`); audit row written.
- Given a pair, When I click Smoke Test, Then a system-authored test message is posted into both Slack and Teams sides containing the `pair_id` and a UUID, and the result is shown in the UI within 10s.

Depends on: 1.13.
Size: M.

---

### Story 1.15 — Admin UI: identity browser

As a Conduit Operator
I want to search and filter all observed identities
so that I can resolve the backlog after a new install.

Acceptance criteria:
- Given the identities view, When I open `/admin/identities`, Then I see a paginated table filterable by status, platform, and free-text search across name and email.
- Given a row, When I click it, Then I see all observations and the current `identity_map` row (if any) and the audit history of that identity.

Depends on: 1.12, 1.10.
Size: M.

---

### Story 1.16 — Admin UI: suggested matches queue

As a Conduit Operator
I want to triage `identity_suggestion` rows in a single screen
so that I can clear the auto-suggestion backlog quickly.

Acceptance criteria:
- Given pending suggestions, When I open `/admin/identities/suggested`, Then I see suggestions sorted by confidence with side-by-side observation cards (avatar, name, email, platform).
- Given a suggestion, When I click Approve, Then an `identity_map` row is created with `status='mapped'` linking both platform IDs, the suggestion is marked `approved`, and an audit row is written with my email as `actor_id`.
- Given a suggestion, When I click Reject, Then it is marked `rejected`; future suggestion runs do not re-create it for the same pair.

Depends on: 1.15, 1.8.
Size: M.

---

### Story 1.17 — Admin UI: unresolved identity queue

As a Conduit Operator
I want to see senders who have no mapping yet
so that I can map them or mark them display-only.

Acceptance criteria:
- Given identities in `unresolved`, When I open `/admin/identities/unresolved`, Then I see them sorted by `last_seen_at` desc with one-click actions: Map (opens picker for the opposite platform), Mark display-only, Suspend.
- Given the Map action, When I pick a destination user, Then a `mapped` `identity_map` row is created with `mapping_source='manual'` and audit `actor_id = my email`.

Depends on: 1.15.
Size: M.

---

### Story 1.18 — Admin UI: conflict resolution

As a Conduit Operator
I want to resolve `conflict` identities by picking the right candidate
so that ambiguous email collisions don't block relay.

Acceptance criteria:
- Given a `conflict` identity, When I open it, Then I see all candidate observations from the opposite platform.
- Given my pick, When I commit, Then non-picked candidates are dismissed (their suggestions move to `rejected`), the picked candidate becomes the `identity_map` row (status `mapped`), and the conflict status clears.

Depends on: 1.17.
Size: S.

---

### Story 1.19 — Admin UI: suspend / restore identity

As a Conduit Operator
I want to suspend an identity (e.g. an offboarded employee)
so that mentions targeting them stop firing while still keeping their history queryable.

Acceptance criteria:
- Given a `mapped` identity, When I click Suspend, Then `status='suspended'`; mentions targeting this identity render plain text only; channel-policy decisions per 1.11 apply for messages they author.
- Given a `suspended` identity, When I click Restore, Then `status='mapped'` and translation resumes.
- Both transitions write audit rows with `actor_id = my email`.

Depends on: 1.10.
Size: S.

---

### Story 1.20 — CSV identity import

As a Conduit Operator
I want to bulk-create or update identity mappings from a CSV
so that initial onboarding doesn't require dozens of clicks.

Acceptance criteria:
- Given a CSV with columns `display_name, canonical_email, slack_user_id, teams_user_id, status`, When I upload it, Then valid rows upsert into `identity_map` with `mapping_source='csv_import'`, invalid rows are reported in a per-row error list, and nothing is committed unless `--dry-run` is unchecked.
- Given a dry-run, When I upload, Then the UI shows "would create N, would update M, errors K" with a downloadable error report.
- Given a row whose `slack_user_id` or `teams_user_id` collides with an existing mapping, When applied, Then the import respects an explicit "overwrite existing" choice; otherwise the row is rejected.
- The import is wrapped in a single transaction. Audit rows are written per identity affected, with `actor_id = my email`.

Depends on: 1.10, 1.12.
Size: M.

---

### Story 1.21 — CSV identity export

As a Conduit Operator
I want to download the current identity map as CSV
so that I can audit it offline or back it up before bulk changes.

Acceptance criteria:
- Given the export endpoint, When I click Export, Then a CSV is streamed with the same columns as the import format, plus `status`, `mapping_source`, `created_at`, `updated_at`.
- The export logs a `data_export` audit row with row count and `actor_id`.

Depends on: 1.20.
Size: S.

---

### Story 1.22 — Admin UI: unresolved mention queue

As a Conduit Operator
I want a screen of mentions that did not translate
so that I can create mappings from the queue or dismiss expected misses.

Acceptance criteria:
- Given recent `unresolved_mention` audit rows, When I open `/admin/mentions`, Then I see one row per unresolved mention with: source platform, source channel, source sender, raw mention text, candidate destination users (if any), and timestamp.
- Given a candidate match, When I click Map, Then the relevant `identity_map` is created or updated and the queue row is marked resolved.
- Given an expected unresolved mention (e.g. a former contractor), When I click Dismiss, Then the row is hidden from the default view but remains in the audit log.

Depends on: 1.5, 1.6, 1.17.
Size: M.

---

### Story 1.23 — Admin UI: audit log viewer

As a Security Reviewer
I want to filter the audit log by time, platform, channel pair, event type, actor, and severity
so that I can answer compliance questions without `psql`.

Acceptance criteria:
- Given the viewer at `/admin/audit`, When I apply filters, Then I see paginated results ordered by `ts desc`.
- Given a row, When I expand it, Then I see the full redacted payload, correlation ID, and checksum; raw message content is never visible.
- Given a viewer role, When they open the page, Then they can read but cannot trigger any state-changing actions.

Depends on: 0.11, 1.12.
Size: M.

---

### Story 1.24 — Admin UI: health dashboard

As a Conduit Operator
I want a single dashboard showing relay success rate, latency, queue depth, dead-letter count, and adapter health
so that I can spot a degraded deployment in seconds.

Acceptance criteria:
- Given the dashboard at `/admin/health`, When I open it, Then I see live counters and a 5-minute success-rate graph; the page auto-refreshes via HTMX every 10 seconds.
- Given the panel, When DB, Slack, Teams, or the secret store is unreachable, Then the corresponding tile turns red and shows the underlying error message.
- Given the same data, When `/health/ready` is hit, Then it returns the same booleans as a JSON object suitable for ALB probes.

Depends on: 1.12.
Size: M.

---

### Story 1.25 — Admin UI: configuration view

As a Conduit Operator
I want to view the loaded YAML config, validate config changes, and trigger a best-effort reload
so that I can roll out non-secret changes without redeploying.

Acceptance criteria:
- Given the page at `/admin/config`, When I open it, Then I see the loaded config tree with secret references shown but values redacted to `********`.
- Given a pasted candidate config, When I click Validate, Then it is parsed and Pydantic-validated and a diff against the current config is shown.
- Given a validated change, When I click Reload, Then the in-process config is replaced for everything **except** Slack/Teams credentials (which require a restart) and an audit row is written.

Depends on: 0.2, 1.12.
Size: M.

---

### Story 1.26 — Phase 1 e2e: bidirectional Dev Harness Green

As a Pilot Stakeholder
I want all eleven Dev Harness Green criteria fully green, in both directions
so that we can declare Phase 1 complete.

Acceptance criteria:
- Given the suite, When I run `pytest tests/e2e/`, Then both directions, threading, mention translation (mapped, unmapped, broadcast), unmapped-channel drop, restart-state-survival, and signature rejection all pass; the `xfail` markers from 0.14 are removed.

Depends on: every story in Epic 1.
Size: S.

---

## Epic 2 — Rich Relay

**Goal:** improve fidelity within Standard Slack Mode. Each story here is an opt-in feature flag in `features.*`. They can largely ship in any order.

---

### Story 2.1 — File and image attachment relay

As a Slack or Teams End User
I want files and images I share to appear on the other side, not just my caption text
so that bridged channels are actually usable for design and ops work.

Acceptance criteria:
- Given a Slack file_share with a single image (≤ 10 MB), When relayed, Then the image is downloaded via `files:read`, validated for MIME and size against `features.files.allowlist`, re-uploaded to Teams, and posted into the destination channel with the same caption text.
- Given a Teams attachment, When relayed, Then the equivalent flow runs in reverse; if the Teams content URL requires bot credentials, those are used.
- Given a file exceeding `features.files.max_bytes` or with a disallowed MIME, When relayed, Then the message is posted with a "🚫 attachment dropped: <reason>" footer and an audit row is written.
- Given object storage configured (S3 or MinIO), When relaying, Then files transit object storage rather than being held in memory.
- `file_metadata` table is created (PRD §14.2) and populated.

Depends on: Epic 1 complete.
Size: L.

---

### Story 2.2 — Private channel support (gated)

As a Conduit Operator
I want to bridge private channels where the bridge bot has been explicitly invited
so that we can extend bridging to confidential channels with appropriate governance.

Acceptance criteria:
- Given `features.private_channels=true` AND the Slack scope `groups:history` AND `groups:read`, When the bot is invited to a private Slack channel, Then it appears in the channel picker.
- Given a private Teams channel where the bot has been added, When picked, Then the pair can be created.
- Given the pair status, When viewed, Then `is_private=true` is shown and a per-pair governance acknowledgement is required from the operator before activation.

Depends on: 1.13.
Size: M.

---

### Story 2.3 — Message edit propagation

As a Slack or Teams End User
I want my edits to propagate so the other side doesn't keep showing my typo
so that the bridged channel matches what each user sees natively.

Acceptance criteria:
- Given a `message_changed` (Slack) or message-update activity (Teams) for a previously relayed message, When processed, Then the destination message is updated in place via the platform's edit API.
- Given an edit older than 24 hours (platform constraint), When processed, Then the relay is best-effort; a warning is logged and an audit row is written if the edit is rejected.
- Given an edit that arrives before its parent, When processed, Then it is queued (same pattern as thread parents in 1.4).

Depends on: 1.4, Epic 2 SDK capability validation.
Size: M.

---

### Story 2.4 — Message delete propagation

As a Slack or Teams End User
I want my deletes to delete on the other side
so that "this never happened" actually means it.

Acceptance criteria:
- Given a `message_deleted` source event for a row in `message_map`, When processed, Then the destination message is deleted via the platform API and `message_map.deleted_at` is set.
- Given a delete that fails permanently (e.g. message older than the platform allows), When the failure is permanent, Then it is dead-lettered and a warning audit row is written; the source delete is NOT undone.
- The audit row records the delete; raw deleted content is not stored.

Depends on: 2.3 (similar update path).
Size: M.

---

### Story 2.5 — Reactions (best-effort)

As a Slack or Teams End User
I want emoji reactions to roughly carry over
so that a 👍 on Slack is at least visible on Teams.

Acceptance criteria:
- Given `features.reactions=true` and a `reaction_added` source event for a relayed message, When processed, Then the bridge bot adds the equivalent reaction to the destination message.
- Given the bot reacts on behalf of N source users, When the destination message is viewed, Then it shows ONE bot reaction per emoji type, with a footnote/audit indicating which source users reacted.
- Given Standard Mode constraints, When operators read the docs, Then the limitation is clearly stated: per-user reaction fidelity is NOT preserved.

Depends on: 0.9.
Size: M.
Notes: The PRD already labels this as best-effort. Don't oversell it.

---

### Story 2.6 — Slack rich block rendering

As a Slack End User
I want bridged messages to use Slack's `blocks` for the attribution header
so that messages look like first-class Slack content, not a wall of text.

Acceptance criteria:
- Given a relayed message, When posted to Slack, Then the attribution header is a Slack `context` block (with avatar image and platform label) and the body is a `section` block.
- Given a message whose body exceeds Slack's per-block character limit, When posted, Then the body is split across `section` blocks; no message is dropped purely because of length.

Depends on: 0.7, 1.3.
Size: S.

---

### Story 2.7 — Teams adaptive card rendering

As a Teams End User
I want bridged messages to use a small adaptive card for attribution
so that the message header is visually distinct from the body.

Acceptance criteria:
- Given a relayed message, When posted to Teams, Then the bridge attaches an Adaptive Card with the sender name, email, source platform, and avatar, and the body remains in the message text for searchability.
- Given a Teams client that doesn't render the card (rare), When viewed, Then the fallback text shows the same attribution header as the v1 bot-header rendering.

Depends on: 0.7, 0.8.
Size: M.

---

## Epic 3 — Production Hardening

**Goal:** prepare the first GA deployment. Everything below is a precondition for handing the system to a customer or operating it under MSA + DPA.

---

### Story 3.1 — Terraform AWS module

As a Conduit Engineer
I want a versioned Terraform module that provisions the AWS deployment target
so that a new client deployment is `terraform apply`, not a runbook.

Acceptance criteria:
- Given the module, When applied to a fresh AWS account, Then it provisions: a VPC with private subnets, an ALB with ACM cert and Route 53 record, an ECS Fargate service, an RDS Postgres (single-AZ for pilot, multi-AZ flag for prod), an S3 bucket (optional), Secrets Manager secrets, KMS keys, and CloudWatch log groups.
- Given the module, When versioned in a per-client config repo, Then `terraform init` pins to a specific module tag.
- Given the deployment, When `terraform destroy` is run, Then the bucket is emptied first and all resources are removed without orphans (excluding any opt-in retain-on-destroy resources clearly documented).

Depends on: 0.13.
Size: L.

---

### Story 3.2 — CI/CD pipeline

As a Conduit Engineer
I want push-to-merge GitHub Actions that lint, test, build, scan, sign, and (on tag) deploy
so that releases are reproducible and signed.

Acceptance criteria:
- Given a PR, When CI runs, Then ruff, mypy strict, unit, integration, and e2e (against ephemeral compose) all pass before merge is allowed.
- Given a push to `main`, When CI runs, Then a Docker image is built, scanned with Trivy, signed with Cosign, accompanied by a CycloneDX SBOM, and pushed to GHCR.
- Given a pushed tag matching `v*`, When CI runs, Then it deploys to staging, runs the smoke suite, and then awaits a manual approval before deploying to production.

Depends on: 3.1.
Size: M.

---

### Story 3.3 — Token rotation runbook (and tested procedure)

As a Conduit Operator
I want a tested procedure for rotating the Slack bot token and the Teams app secret
so that scheduled rotation does not drop messages.

Acceptance criteria:
- Given the runbook, When followed end-to-end against staging, Then no message is lost during rotation (queue depth temporarily ticks up but drains).
- Given the procedure, When automated as a `make rotate-slack` / `make rotate-teams`, Then it can be invoked from a developer laptop with the right `aws-vault` profile.
- Given an in-flight rotation that fails partway, When triaged, Then the runbook explains how to roll back to the previous token.

Depends on: 3.1, 0.2.
Size: M.

---

### Story 3.4 — Backup, restore, and DR

As a Conduit Operator
I want documented and tested backup/restore for Postgres and configuration
so that we can meet pilot RPO/RTO targets.

Acceptance criteria:
- Given RDS automated backups configured by 3.1, When the runbook is followed, Then a deployment can be restored from a snapshot into a fresh environment within the documented RTO.
- Given the restore, When verified, Then `message_map`, `identity_map`, and `audit_log` are intact and a smoke test passes.
- Given the procedure, When run quarterly, Then the result is recorded; a missed quarter is a finding.

Depends on: 3.1.
Size: M.
Notes: RPO/RTO targets are an open question (PRD §25). This story locks them down before GA.

---

### Story 3.5 — Penetration test and remediation

As a Security Reviewer
I want an external pentest of the v1 deployment
so that GA can be approved.

Acceptance criteria:
- Given a scoped engagement, When complete, Then a written report identifies findings categorized critical / high / medium / low.
- Given findings, When triaged, Then critical and high findings are remediated or formally accepted with documented compensating controls before GA.
- Given remediation, When verified, Then a follow-up retest confirms each fix.

Depends on: 3.1, 3.2.
Size: L.

---

### Story 3.6 — Incident response runbook

As a Conduit Operator
I want an incident-response runbook
so that on-call can act in the first 30 minutes of an incident without paging the architect.

Acceptance criteria:
- Given the runbook, When read by someone outside the team, Then they can follow it to: detect (which alerts mean what), triage (which dashboards to look at), mitigate (pause channel pairs, drain queue, rotate tokens), communicate (which Slack channel / status page to update), and post-mortem (template).
- Given a tabletop exercise, When run quarterly, Then the runbook is exercised and gaps are filed as stories.

Depends on: 1.24, 3.3.
Size: S.

---

### Story 3.7 — Client handoff package

As a Pilot Stakeholder
I want a client handoff package
so that BitStorm-managed → client-managed transitions are not bespoke.

Acceptance criteria:
- Given a packaged handoff, When delivered, Then it contains: deployment IaC repo (or pointer), runbooks, identity-map export, audit retention policy, RACI for ongoing operations, and a known-limitations doc summarising PRD §24.
- Given a client signs the handoff acknowledgement, When the cutover happens, Then BitStorm credentials in Slack/Teams/AWS are rotated to client-controlled credentials.

Depends on: 3.1, 3.3, 3.4, 3.6, 1.21.
Size: M.

---

### Story 3.8 — GA acceptance gate

As a Pilot Stakeholder
I want a single checklist
so that "ready for GA" is not subjective.

Acceptance criteria:
- The 18 acceptance criteria in PRD §23 are each represented by a passing test, an open finding, or a written acceptance with sign-off.
- The checklist is published in `docs/GA_CHECKLIST.md` and linked from the project README.

Depends on: every prior phase.
Size: S.

---

## Epic 4 — Enhanced Identity Mode (deferred / demand-driven)

This epic is intentionally not broken into stories yet. It re-opens with stories only when a customer concretely requests Enterprise Grid, SCIM, or proxy-identity behaviours. The PRD §3.2 lists the candidate capabilities; turning them into stories at that point is the next planning exercise — not v1 work.

---

## Open questions and pushbacks tracked here

These are recorded so that stories above are cleanly auditable against future doc edits.

| # | Source | Pushback / question | Where it lands |
|---|---|---|---|
| 1 | `SYSTEM_DESIGN.md` ADR-003 | ADR pre-commits to Bot Framework before Phase -1 spike. | Story -1.4 — spike rewrites the ADR. |
| 2 | `SYSTEM_DESIGN.md` §4.1 | `BackgroundTasks` for relay dispatch is fragile inside Slack's 3-second budget. | Story 0.4 — outbox pattern via `relay_event`. |
| 3 | `SYSTEM_DESIGN.md` §4.2 | Loop prevention only checks `bot_id == self_bot_id`; misses app-as-user posts. | Story 0.10 — both `bot_id` and `bot_user_id` filters, plus `message_map` and `content_hash` checks. |
| 4 | `SYSTEM_DESIGN.md` §4.5 | Teams→Slack mention translation joins on `identity_map.display_name == teams_name`. Display names are not unique. | Story 1.6 — translate using `entities[].mentioned.id` / `aadObjectId`; update SYSTEM_DESIGN to match. |
| 5 | PRD §25 (open) | Final Teams ingress model. | Story -1.4. |
| 6 | PRD §25 (open) | Should private channels be v1.0, v1.1, or Phase 2? | Story 2.2 — Phase 2, gated by feature flag and explicit governance acknowledgement. |
| 7 | PRD §25 (open) | Pilot RPO/RTO targets. | Story 3.4 — locked down before GA. |
| 8 | PRD §25 (open) | Operator of GA: BitStorm vs client vs shared. | Story 3.7 — handoff package answers per-deployment. |
| 9 | Repo naming | Directory is `conduit/`; PRD calls it BitStorm Bridge. | This document picks **Conduit** as the canonical name; PRD title is left as-is for traceability. |
| 10 | PRD §1 | "DSI ↔ DevHouse" is the eventual production target; v1 sandboxes are BitStorm-owned tenants. | Stories -1.2 and -1.3. |

---

## Critical-path summary

The shortest path to a usable product is:

1. Sandboxes up + Teams SDK chosen (`-1.2`, `-1.3`, `-1.4`).
2. Repo + DB + config + ack-then-process ingress (`-1.1`, `0.1`, `0.2`, `0.3`, `0.4`).
3. Slack→Teams happy path with audit + loop prevention (`0.5`–`0.11`).
4. Retry worker + dev harness green (`0.12`–`0.14`).
5. Reverse direction + threading + mention translation **using stable IDs** (`1.1`, `1.2`, `1.3`, `1.4`, `1.5`, `1.6`).
6. Admin UI auth + channel/identity surfaces (`1.12`–`1.22`).
7. Production hardening (Epic 3) before any external deployment.

Phase 2 features are valuable but each is independently shippable; none of them block the v1 GA gate (PRD §23).
