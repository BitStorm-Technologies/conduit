# Cross-Platform Messaging Bridge

**Product Requirements Document**  

A reusable BitStorm platform asset for bridging Microsoft Teams ↔ Slack

**Initial Deployment:** DSI ↔ DevHouse  

**Mode:** Standard Slack Mode, no Slack Enterprise Grid requirement

| | |
|---|---|
| **Document Owner** | Joe Hark, Founder — BitStorm Technologies |
| **Version** | 0.3 — Draft |
| **Date** | May 9, 2026 |
| **Classification** | Confidential — BitStorm Internal & Authorized Client Recipients |
| **Supersedes** | v0.1 draft PRD :contentReference[oaicite:0]{index=0} |

---

## 1. Executive Summary

BitStorm will build a self-hosted, single-tenant messaging bridge that relays conversations between Microsoft Teams and Slack. The initial deployment serves DSI, a Teams-first organization, and DevHouse, a Slack-first organization, so the two teams can collaborate from their preferred tools without forcing either side to fully migrate platforms.

This bridge is a reusable BitStorm platform asset, not a SaaS product. Each client engagement that needs cross-platform messaging receives its own isolated deployment, configured through declarative files and an admin UI, deployed on AWS by default, and portable to any Docker-capable target.

The major v0.2 product decision is that **v1 will not require Slack Enterprise Grid**. The bridge must work with an ordinary Slack workspace installation. As a result, v1 will use **manual identity mapping and display-fidelity attribution** rather than Slack guest provisioning or true native/proxy authorship.

> **Strategic positioning.** One codebase, configured per client. Single-tenant per deployment. AWS-native by default, Docker-portable everywhere. Standard Slack compatibility first. Enterprise identity automation later, where platform plan and admin APIs allow.

---

## 2. Locked-In Decisions

| Decision | Choice |
|---|---|
| Slack requirement | **No Slack Enterprise Grid requirement for v1** |
| Slack install model | Workspace-level Slack app install |
| Teams requirement | One Microsoft 365 / Teams tenant per deployment |
| Topology | One Teams tenant ↔ one Slack workspace per deployment |
| Tenancy | One bridge pair deployment per client engagement; isolated DB, secrets, logs, and compliance boundary |
| Identity model, v1 | Manual identity mapping with display-fidelity attribution |
| Proxy/guest provisioning | Deferred; not part of v1 |
| Slack guest automation | Deferred; not part of v1 |
| Native per-user authorship | Deferred; not promised in v1 |
| Channel mapping | Dynamic channel mapping via admin UI, with YAML seed config |
| Channel scope, v1 | Public/standard channels first; private channels optional after explicit app membership and governance support |
| Message fidelity, v1 | Reliable message relay, sender display attribution, thread mapping, basic mention translation |
| Message author, v1 | Bridge app/bot is the technical author; originating human is shown clearly in message content/header |
| Hosting | BitStorm-built Docker image; AWS ECS Fargate + RDS Postgres + S3 + Secrets Manager as default target |
| Admin UI | Bundled with the bridge deployment; separate port and auth scope |
| Product mode | Standard Slack Mode first; Enhanced Identity Mode later |

---

## 3. Product Modes

The bridge supports two conceptual modes. Only **Standard Slack Mode** is in scope for v1.

### 3.1 Standard Slack Mode — v1

Standard Slack Mode works with an ordinary Slack workspace.

Characteristics:

- No Slack Enterprise Grid dependency.

- No Slack `admin.*` scopes.

- No Slack guest provisioning.

- No SCIM dependency.

- No assumption that external Teams users exist as Slack users.

- Messages are posted by the bridge app/bot.

- Originating sender name, avatar, email, and platform are displayed in the relayed message.

- Manual identity mapping is available in the admin UI.

- Known destination users can be natively mentioned.

- Unknown or unmapped users degrade to plain-text attribution.

- Unmapped mentions degrade to plain text without notification.

- Channel mappings are manually configured by an operator.

Standard Slack Mode is the default product posture.

### 3.2 Enhanced Identity Mode — future

Enhanced Identity Mode is a later optional capability for customers whose Slack and Microsoft environments support stronger identity automation.

Possible future capabilities:

- Slack Enterprise Grid support.

- Slack admin APIs.

- Slack SCIM integration where supported.

- Slack guest provisioning.

- Teams guest provisioning.

- Directory-backed lifecycle automation.

- Proxy identity management.

- Higher-fidelity native attribution.

- Stronger offboarding and profile sync automation.

Enhanced Identity Mode is not required for the DSI ↔ DevHouse v1 pilot.

---

## 4. Background & Motivation

Microsoft’s native cross-org collaboration model works best when both parties use Teams. Slack’s native cross-org collaboration model works best when both parties use Slack. There is no first-party path that lets a Teams-first organization and a Slack-first organization collaborate in their native tools with durable channel, thread, and identity mapping.

The current workaround is to force one side to maintain accounts in the other side’s platform. That introduces friction, missed messages, duplicate notifications, license cost, and tool fatigue.

Commercial bridges exist, but they introduce friction for engagements like DSI ↔ DevHouse:

1. Message data may flow through a third-party SaaS vendor.

2. Pricing often scales per seat.

3. The customer cannot extend, harden, or self-host the platform.

4. Deployment and compliance posture are controlled by the vendor.

5. Identity behavior may not match the client’s governance needs.

BitStorm will instead own a hardened reference implementation that can be deployed per engagement.

---

## 5. Goals & Non-Goals

## 5.1 Goals

### Standard Slack compatibility

The bridge must work without Slack Enterprise Grid. v1 must be installable into an ordinary Slack workspace by an authorized workspace owner or admin.

### Reliable cross-platform relay

Users should be able to send and receive messages across Teams and Slack channels with durable mapping, retries, loop prevention, and auditability.

### Display-fidelity attribution

The originating human must be clearly visible on the destination platform, even when that person does not exist as a native user there.

Example Slack rendering:

```text

Jane Miller via Teams

jane@dsi.example

Can someone review this deployment note?

````

Example Teams rendering:

```text

Jane Miller via Slack

jane@devhouse.example

Can someone review this deployment note?

```

### Manual identity mapping

Operators must be able to map Slack users and Teams users through an admin UI. The mapping should support exact matches, suggested matches, conflicts, display-only users, and suspended users.

### Reusability

Spinning up a new bridge deployment should be a configuration exercise, not a new engineering project.

### Operational simplicity

A single Docker image should run the relay API, admin UI, and background jobs. Stateful dependencies are external and pluggable.

### Defensible security posture

SOC2-aligned controls should be implemented from day one, including signed webhook validation, token isolation, audit logging, encrypted state, and least-privilege permissions.

---

## 5.2 Non-Goals

### No Slack Enterprise dependency in v1

v1 must not require:

* Slack Enterprise Grid.

* Slack org-level app installation.

* Slack `admin.*` scopes.

* Slack guest provisioning APIs.

* Slack SCIM.

* Slack guest lifecycle automation.

### Not a SaaS product

No multi-tenant runtime, public plan tiers, shared customer database, or hosted public dashboard.

### Not a generic integration framework

Slack ↔ Teams is the v1 contract. Other platform pairings are out of scope.

### Not a file-sync product

File attachments may be relayed as part of messages in a later phase. General-purpose file synchronization is out of scope.

### Not a compliance archive

The bridge is not the compliance system of record. Slack and Teams remain the native systems of record for retention, search, eDiscovery, and legal hold unless a client separately specifies an archival integration.

### No end-user self-onboarding

Bridge installation and channel mapping are admin/operator actions.

---

## 6. Fidelity Contract

The term “full fidelity” is intentionally avoided in v1 because Slack and Teams differ in authorship, identity, reaction, edit, delete, and permission semantics.

The product instead defines explicit fidelity levels.

| Level  |                       Name | v1 Target? | Description                                                                                                        |
| ------ | -------------------------: | ---------: | ------------------------------------------------------------------------------------------------------------------ |
| **F0** |             Relay fidelity |        Yes | Messages move reliably between mapped channels with durable message IDs, audit logs, retries, and loop prevention. |
| **F1** |           Display fidelity |        Yes | Originating sender is visibly represented by name, email, avatar where available, and source platform.             |
| **F2** |   Native identity fidelity |         No | Destination platform treats the sender as a real native user.                                                      |
| **F3** | Provisioned proxy fidelity |         No | Bridge creates and manages destination guest/proxy accounts.                                                       |

v1 targets **F0 + F1**.

F2/F3 are future Enhanced Identity Mode capabilities.

---

## 7. Scope

## 7.1 In Scope — v1

* One Slack workspace ↔ one Microsoft Teams tenant per deployment.

* Workspace-level Slack app installation.

* Teams app/bot installation in the target Microsoft 365 tenant.

* Public/standard channel relay.

* Multiple channel pairs per deployment.

* Bidirectional text message relay.

* Thread/reply mapping.

* Basic formatting conversion.

* Basic URL preservation.

* Basic mention translation for mapped users.

* Plain-text fallback for unmapped mentions.

* Manual channel mapping through admin UI.

* Manual identity mapping through admin UI.

* CSV import/export for identity mappings.

* Display-only identities.

* Unresolved identity queue.

* Unresolved mention queue.

* Durable `message_map`.

* Durable `identity_map`.

* Audit log.

* Health checks.

* Retry queue.

* Dead-letter handling.

* Loop prevention.

* Docker Compose local profile.

* AWS deployment profile.

## 7.2 Optional in v1, Subject to Spike

These are desirable but may move to v1.1 depending on API validation and implementation risk:

* Private Slack channels where the bridge app is explicitly invited.

* Private Teams channels where the Teams app/bot has explicit access.

* File and image attachments.

* Message edits.

* Message deletes.

* Reactions.

* Slack sender customization using display name/avatar.

* Teams card rendering for richer attribution.

## 7.3 Deferred

* Slack Enterprise Grid support.

* Slack guest provisioning.

* Slack SCIM.

* Slack org-level admin APIs.

* Teams guest provisioning.

* Proxy identity management.

* True native/proxy authorship.

* 1:1 direct messages.

* Group direct messages.

* Voice/video call bridging.

* Calendar integration.

* Federated search.

* Compliance archive integration.

* Multi-workspace Slack Enterprise Grid routing.

* Multi-tenant SaaS runtime.

---

## 8. Strategic Positioning in the BitStorm Catalog

This asset extends the BitStorm catalog from custom AI engineering to installable platform assets configured per client.

The v1 positioning is:

> **Reliable cross-platform channel relay with clear human attribution, manual identity mapping, and no Slack Enterprise Grid dependency.**

This makes the bridge usable by a broader set of clients than an Enterprise-only product. Customers with stronger identity/governance requirements can later use Enhanced Identity Mode if their platform plans and admin controls support it.

### Deployment archetypes

| Archetype                      | Who runs it                                                                | When to choose                                                                  |
| ------------------------------ | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| **BitStorm-managed**           | BitStorm operates the AWS deployment under MSA + DPA                       | Client wants white-glove operations and has no internal capacity                |
| **Client-managed AWS**         | Client’s own AWS account; BitStorm provides Terraform, image, and runbooks | Client has cloud-native operations and wants to own the perimeter               |
| **Client-managed self-hosted** | Client’s own infra; Docker image plus self-contained profile               | Compliance, data residency, or budget constraints rule out BitStorm-managed AWS |

The DSI ↔ DevHouse pilot is expected to begin as BitStorm-managed, with a defined handoff path if either party later wants client-managed operations.

---

## 9. Development and Sandbox Environments

Development should not begin against BitStorm production Slack or a normal personal/business Microsoft 365 tenant unless no sandbox option is available.

### Required v1 sandboxes

| Sandbox                                    | Purpose                                                                                                                                                                        |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Standard Slack sandbox workspace**       | Validate ordinary Slack workspace installation, non-Enterprise scopes, public channels, private channel behavior, `chat.postMessage`, threads, mentions, and admin UI mapping. |
| **Microsoft 365 / Teams developer tenant** | Validate Teams app/bot installation, channel discovery, message ingress, outbound bot posting, RSC or equivalent channel event access, and tenant admin consent.               |

### Optional future sandbox

| Sandbox                      | Purpose                                                                                                                                     |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| **Slack Enterprise sandbox** | Validate future Enhanced Identity Mode, Slack admin APIs, SCIM, guest provisioning, org-level app install, and stronger lifecycle controls. |

### Development environment names

Suggested:

```text

Slack workspace: bitstorm-bridge-standard-sandbox

Teams tenant/team: BitStorm Bridge Sandbox

Slack channels:

  #bridge-dev

  #bridge-noise

Teams channels:

  bridge-dev

  bridge-noise

```

### Sandbox success criteria

The first development milestone is **Dev Harness Green**:

1. A Slack message in `#bridge-dev` appears in Teams `bridge-dev`.

2. A Teams message in `bridge-dev` appears in Slack `#bridge-dev`.

3. The bridge persists source and destination message IDs.

4. Duplicate source events do not create duplicate destination messages.

5. Invalid Slack signatures are rejected.

6. Invalid Teams requests are rejected.

7. Unmapped channels are dropped with audit entries.

8. Unmapped users relay in display-only mode.

9. Unmapped mentions degrade to plain text.

10. Restarting the bridge does not lose mapping state.

11. The setup can be recreated from repo instructions.

---

## 10. System Architecture

The bridge is composed of logical components packaged as a single Docker image. Stateful dependencies are external and pluggable.

### 10.1 Component overview

| Component                          | Responsibility                                                                                                                    |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| **Ingress / request verification** | Validates Slack webhook signatures, Teams webhook/bot request tokens, timestamp windows, and replay protection.                   |
| **Relay engine**                   | Normalizes platform-native events, applies channel-mapping rules, deduplicates events, and dispatches to the destination adapter. |
| **Slack adapter**                  | Handles Slack Events API ingress and Slack Web API outbound posting.                                                              |
| **Teams adapter**                  | Handles Teams app/bot ingress and outbound posting.                                                                               |
| **Identity service**               | Resolves senders, recipients, and mentions through manual and suggested mappings.                                                 |
| **Presentation service**           | Renders destination messages with source attribution, fallback labels, and platform-specific formatting.                          |
| **File pipeline**                  | Deferred or optional. Handles attachment staging, validation, and re-upload.                                                      |
| **Admin UI + API**                 | Authenticated operator interface for channel mapping, identity mapping, audit logs, and health.                                   |
| **Audit service**                  | Writes append-only records for relay events, errors, admin actions, dropped messages, and unresolved identities.                  |
| **Queue / retry worker**           | Handles retryable delivery failures, backoff, dead-lettering, and delayed parent-message reconciliation.                          |

### 10.2 Data flow: Slack → Teams

1. Slack posts a message event to the bridge ingress.

2. Ingress validates the Slack signature and timestamp.

3. Relay engine deduplicates the event.

4. Relay engine resolves the Slack channel through `channel_map`.

5. If the channel is unmapped, the event is dropped with an audit entry.

6. Identity service resolves the Slack user through `identity_map` or creates an unresolved/display-only observation.

7. Mentions are translated for mapped Teams users.

8. Unmapped mentions are rendered as plain text and logged.

9. Presentation service renders a Teams message with source attribution.

10. Teams adapter posts the message as the bridge app/bot.

11. Bridge stores Slack `channel_id` + `ts` and Teams message ID in `message_map`.

12. Audit service records the successful relay.

### 10.3 Data flow: Teams → Slack

1. Teams posts a message event/activity to the bridge ingress.

2. Ingress validates the Teams request token/JWT.

3. Relay engine deduplicates the event.

4. Relay engine resolves the Teams channel through `channel_map`.

5. If the channel is unmapped, the event is dropped with an audit entry.

6. Identity service resolves the Teams user through `identity_map` or creates an unresolved/display-only observation.

7. Mentions are translated for mapped Slack users.

8. Unmapped mentions are rendered as plain text and logged.

9. Presentation service renders a Slack message with source attribution.

10. Slack adapter posts the message using the bridge app/bot.

11. Bridge stores Teams message ID and Slack `channel_id` + `ts` in `message_map`.

12. Audit service records the successful relay.

### 10.4 Loop prevention

Loop prevention is required from day one.

The bridge must ignore:

* Slack messages created by the bridge app/bot.

* Teams messages created by the bridge app/bot.

* Events whose source message ID already exists as a destination message in `message_map`.

* Retry events with the same source event ID and content hash.

* Edited relayed messages that do not materially change source content.

Each outbound message must be tagged internally with enough metadata to identify bridge-originated traffic on the return path.

---

## 11. Identity Model

## 11.1 v1 principle

v1 identity is **manual mapping plus display attribution**, not proxy provisioning.

Manual identity mapping means:

```text

This Slack user, this Teams user, and this email represent the same human.

```

It does not mean:

```text

Create a guest account for this human on the other platform.

```

## 11.2 Identity states

| Status         | Meaning                                                  | Relay behavior                                                         |
| -------------- | -------------------------------------------------------- | ---------------------------------------------------------------------- |
| `unresolved`   | Seen on one platform only; no mapping exists             | Relay with display attribution                                         |
| `suggested`    | Bridge found a likely match by email or name             | Relay with display attribution; admin can approve                      |
| `mapped`       | Admin confirmed Slack ↔ Teams identity                   | Use mapped identity for attribution and mention translation            |
| `display_only` | User has no destination account or no mapping is desired | Relay with explicit sender label; no native mention                    |
| `conflict`     | Multiple possible matches exist                          | Require admin review                                                   |
| `suspended`    | User is offboarded, disabled, or intentionally blocked   | Do not translate mentions; policy determines whether to relay messages |

Future Enhanced Identity Mode may add:

```text

proxy_pending

proxy_active

proxy_suspended

```

These are not v1 states.

## 11.3 Identity matching

The bridge should support:

* Exact email match.

* Case-insensitive email match.

* Alias-aware email match where configured.

* Display-name similarity suggestions.

* Manual override.

* CSV import/export.

* Per-channel identity policy.

* Audit history for mapping changes.

Email is useful for matching, but immutable platform IDs are the durable identifiers.

## 11.4 Identity admin workflow

Recommended flow:

```text

Source user appears in a bridged message

→ bridge records platform identity observation

→ bridge attempts email/name suggestion

→ bridge creates identity candidate

→ admin approves, edits, maps manually, or marks display-only

→ future messages and mentions use the mapping

```

Operators should not normally paste raw platform IDs. The admin UI should search Slack and Teams directories and let operators choose people by name/email.

## 11.5 Display attribution

Default v1 rendering should use **bot-header mode**.

Slack example:

```text

BitStorm Bridge

Jane Miller via Teams

jane@dsi.example

Can someone review this deployment?

```

Teams example:

```text

BitStorm Bridge

Jane Miller via Slack

jane@devhouse.example

Can someone review this deployment?

```

Optional later rendering modes:

| Mode                   | Description                                                                             | v1 Default? |

| ---------------------- | --------------------------------------------------------------------------------------- | ----------: |

| Bot-header mode        | Bridge app/bot is visible technical author; source human appears in message header/body |         Yes |

| Customized sender mode | Destination message visually uses source name/avatar where platform permits             |          No |

| Proxy identity mode    | Destination platform treats source human as a real/proxy user                           |          No |

## 11.6 Mention translation

Mention behavior must be deterministic.

```text

If destination user exists and is mapped:

  use native destination mention syntax

If destination user is not mapped:

  render the mention as plain text

If destination platform cannot notify that user:

  do not imply a notification was sent

```

Example Teams source:

```text

@Jane Miller can you review this?

```

Slack result when Jane is mapped:

```text

<@U123> can you review this?

```

Slack result when Jane is unmapped:

```text

Jane Miller can you review this?

```

Every unmapped mention creates an audit entry and increments the unresolved-mention metric.

## 11.7 Channel-level identity policy

Each channel pair can define an identity policy.

| Policy                         | Behavior                                                            |

| ------------------------------ | ------------------------------------------------------------------- |

| `display_fallback`             | Relay all messages; unmapped users appear with sender label         |

| `require_mapping_for_mentions` | Relay messages, but only translate native mentions for mapped users |

| `strict_mapped_only`           | Queue or reject messages from unmapped users                        |

| `disabled`                     | Do not relay messages for this channel pair                         |

Default:

```yaml

identity_policy: display_fallback

```

---

## 12. Feature Specifications

| Feature                 | v1 Behavior                                                                      | Notes                                      |

| ----------------------- | -------------------------------------------------------------------------------- | ------------------------------------------ |

| Plain text              | Relay bidirectionally                                                            | Required                                   |

| Basic formatting        | Convert common Slack/Teams formatting; fall back to plain text where unsupported | Required                                   |

| URLs                    | Preserve links                                                                   | Required                                   |

| Sender attribution      | Show source name, email where available, and source platform                     | Required                                   |

| Manual identity mapping | Admin-managed mapping between Slack and Teams users                              | Required                                   |

| Unmapped users          | Relay in display-only mode                                                       | Required                                   |

| Mentions                | Translate only when destination user is mapped                                   | Required                                   |

| Unmapped mentions       | Render plain text and log warning                                                | Required                                   |

| Threads/replies         | Preserve parent/child relationships using `message_map`                          | Required for v1 GA, may follow initial MVP |

| Channel mapping         | Admin UI plus YAML seed config                                                   | Required                                   |

| Public channels         | Supported                                                                        | Required                                   |

| Private channels        | Supported only with explicit app membership and governance rules                 | Optional / v1.1                            |

| Files/images            | Re-upload to destination where supported; validate size and MIME                 | Optional / v1.1                            |

| Edits                   | Propagate where supported and safe                                               | Optional / v1.1                            |

| Deletes                 | Propagate where supported and safe; retain audit metadata only                   | Optional / v1.1                            |

| Reactions               | Best-effort; no native per-user guarantee in Standard Mode                       | Optional / v1.1                            |

| DMs                     | Not supported                                                                    | Deferred                                   |

| Guest provisioning      | Not supported in v1                                                              | Deferred                                   |

| Native/proxy authorship | Not supported in v1                                                              | Deferred                                   |

---

## 13. Admin UI

The admin UI is bundled with the bridge but exposed on a separate port and protected by separate authentication and authorization rules.

It is designed for operators, not end users.

### 13.1 Surfaces

#### Channel Mapping

Operators can:

* List channel pairs.

* Create a channel pair.

* Pause a channel pair.

* Resume a channel pair.

* Delete a channel pair.

* Configure directionality.

* Configure identity policy.

* Configure private-channel eligibility.

* View last relay time and error status.

* Run a smoke test.

#### Identity Map

Operators can:

* Search identities by name, email, Slack ID, Teams ID, or status.

* View unresolved users.

* View suggested matches.

* Approve suggested matches.

* Create manual mappings.

* Mark users as display-only.

* Resolve conflicts.

* Suspend identities.

* Restore identities.

* Import mappings from CSV.

* Export mappings to CSV.

* View identity audit history.

The identity UI should show human-readable records first.

Example:

| Person      | Slack                   | Teams              | Status         | Action            |

| ----------- | ----------------------- | ------------------ | -------------- | ----------------- |

| Jane Miller | `jane@devhouse.example` | `jane@dsi.example` | `suggested`    | Approve           |

| Omar Shah   | Not found               | `omar@dsi.example` | `display_only` | Edit              |

| Alex Kim    | 2 possible Slack users  | `alex@dsi.example` | `conflict`     | Resolve           |

| Pat Lee     | `pat@devhouse.example`  | Not found          | `unresolved`   | Mark display-only |

#### Unresolved Mention Queue

Operators can:

* See mentions that did not translate.

* See source message metadata.

* See candidate destination users.

* Create a mapping from the queue.

* Dismiss expected unresolved mentions.

* Export unresolved mention data for review.

#### Audit Log Viewer

Operators can filter by:

* Time range.

* Channel pair.

* Platform.

* User.

* Event type.

* Error code.

* Admin actor.

* Message mapping ID.

Sensitive message content should be redacted by default.

#### Health Dashboard

Operators can view:

* Relay success rate.

* Relay latency.

* Queue depth.

* Dead-letter count.

* Adapter health.

* Slack token status.

* Teams token/app status.

* DB connectivity.

* Unresolved identity rate.

* Unresolved mention rate.

* Recent failures.

#### Configuration

Operators can:

* View loaded YAML config.

* Validate config.

* Trigger config reload where supported.

* View deployment metadata.

* View bridge version and schema version.

### 13.2 Removed from v1 admin UI

These actions are not part of v1:

* Force Slack guest invite.

* Reprovision Slack guest.

* Suspend Slack guest.

* Restore Slack guest.

* SCIM sync controls.

* Enterprise org app controls.

* Proxy account lifecycle management.

These may return in Enhanced Identity Mode.

---

## 14. Data Model

All persistent state lives in a per-deployment Postgres instance. No state is shared across deployments.

### 14.1 Core tables

| Table                  | Purpose                                                                                       | Key fields                                                                                                                                                                                                      |

| ---------------------- | --------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |

| `channel_map`          | Maps Slack channels to Teams channels                                                         | `pair_id`, `slack_team_id`, `slack_channel_id`, `teams_tenant_id`, `teams_team_id`, `teams_channel_id`, `direction`, `identity_policy`, `status`, `is_private`                                                  |

| `message_map`          | Maps source and destination messages for threads, edits, deletes, dedupe, and loop prevention | `message_map_id`, `pair_id`, `slack_channel_id`, `slack_ts`, `teams_team_id`, `teams_channel_id`, `teams_message_id`, `parent_message_map_id`, `content_hash`, `created_at`, `updated_at`                       |

| `identity_map`         | Canonical manual or approved identity mapping                                                 | `identity_id`, `canonical_email`, `display_name`, `slack_team_id`, `slack_user_id`, `teams_tenant_id`, `teams_user_id`, `teams_aad_oid`, `status`, `mapping_source`, `created_by`, `updated_by`, `last_seen_at` |

| `identity_observation` | Platform identities observed before or after mapping                                          | `observation_id`, `platform`, `platform_user_id`, `email`, `display_name`, `avatar_url_hash`, `first_seen_at`, `last_seen_at`, `candidate_identity_id`                                                          |

| `identity_suggestion`  | Suggested cross-platform matches                                                              | `suggestion_id`, `source_observation_id`, `target_observation_id`, `match_reason`, `confidence`, `status`                                                                                                       |

| `audit_log`            | Append-only operator and relay audit events                                                   | `audit_id`, `ts`, `actor_type`, `actor_id`, `event_type`, `target_type`, `target_id`, `severity`, `redacted_payload`, `checksum`                                                                                |

| `relay_event`          | Event ingestion, dedupe, retry, and DLQ tracking                                              | `event_id`, `platform`, `source_event_id`, `pair_id`, `status`, `attempt_count`, `last_error`, `next_retry_at`, `created_at`                                                                                    |

| `oauth_tokens`         | Encrypted OAuth/token metadata where DB storage is needed in addition to secret store         | `platform`, `scope_set`, `encrypted_token`, `expires_at`, `rotated_at`                                                                                                                                          |

### 14.2 Optional / later tables

| Table                  | Purpose                                                      |

| ---------------------- | ------------------------------------------------------------ |

| `file_metadata`        | Attachment lineage, staging references, destination file IDs |

| `reaction_map`         | Reaction propagation and duplicate prevention                |

| `edit_history`         | Optional edit tracking if required by compliance profile     |

| `proxy_identity`       | Future Enhanced Identity Mode guest/proxy account tracking   |

| `directory_sync_state` | Future SCIM/Graph directory sync state                       |

### 14.3 Retention

| Data                  | Default Retention                                                   |

| --------------------- | ------------------------------------------------------------------- |

| Audit log             | Minimum 1 year, configurable up to 7 years                          |

| Message map           | Lifetime of deployment                                              |

| Identity map          | Lifetime of deployment, with soft-delete/suspended status           |

| Identity observations | Configurable; default 1 year after last seen                        |

| Relay event metadata  | 90 days, longer for failures                                        |

| File metadata         | Lifetime of related message mapping if file relay is enabled        |

| Raw message content   | Not stored by default beyond transient processing and redacted logs |

---

## 15. Permissions and Consent

The v1 permissions model must support ordinary Slack workspaces and avoid Enterprise-only assumptions.

## 15.1 Slack scopes

### Required for v1 public-channel relay

| Scope              | Purpose                                                   |

| ------------------ | --------------------------------------------------------- |

| `channels:read`    | Discover public channels for admin mapping                |

| `channels:history` | Receive/read public channel message events where required |

| `chat:write`       | Post relayed messages                                     |

| `users:read`       | Resolve Slack users for identity mapping                  |

| `users:read.email` | Match Slack users to Teams users by email                 |

| `team:read`        | Read workspace metadata for install/config display        |

### Optional

| Scope                  | Purpose                                                               |

| ---------------------- | --------------------------------------------------------------------- |

| `chat:write.public`    | Post to public channels without manually inviting the app, if desired |

| `chat:write.customize` | Future/custom option for sender display name/avatar presentation      |

| `groups:read`          | Private channel discovery                                             |

| `groups:history`       | Private channel message events where the app has access               |

| `files:read`           | Read attachments for relay                                            |

| `files:write`          | Upload attachments to Slack                                           |

| `reactions:read`       | Read reactions                                                        |

| `reactions:write`      | Write reactions                                                       |

### Removed from v1

| Scope               | Reason                                                                            |

| ------------------- | --------------------------------------------------------------------------------- |

| `admin.users:write` | Requires Enterprise/admin assumptions; only relevant to future guest provisioning |

| `admin.users:read`  | Not needed for Standard Slack Mode                                                |

| `channels:manage`   | Channel creation/management is manual in v1                                       |

| `groups:write`      | Private channel creation/management is manual in v1                               |

| SCIM scopes         | Not part of v1                                                                    |

## 15.2 Microsoft / Teams permissions

v1 should use a Teams app/bot model for posting and receiving channel messages where possible. Microsoft Graph permissions should be limited to discovery, identity resolution, and optional lifecycle operations.

### Required or expected for v1

| Permission / Capability                      | Purpose                                                    |

| -------------------------------------------- | ---------------------------------------------------------- |

| Teams app/bot installation                   | Allow the bridge to participate in selected teams/channels |

| Resource-specific channel access, where used | Receive channel messages from selected teams/channels      |

| Team/channel discovery permissions           | Populate admin UI channel picker                           |

| User read permissions                        | Resolve Teams users and emails for identity mapping        |

| Bot/application credentials                  | Send bridge-authored messages into mapped channels         |

Exact Microsoft permission names and consent mechanics must be validated during Phase -1 API validation and captured in the install runbook.

### Removed from v1

| Permission / Capability                  | Reason                               |

| ---------------------------------------- | ------------------------------------ |

| Teams guest invitation/provisioning      | No proxy identity provisioning in v1 |

| Broad team membership management         | Not needed for Standard Slack Mode   |

| App-only live posting as arbitrary users | Not part of v1 identity model        |

| Directory lifecycle sync                 | Deferred to Enhanced Identity Mode   |

---

## 16. Configuration Model

The platform-vs-client split is the central reusability mechanism.

Each deployment is controlled through:

1. A declarative YAML config.

2. Secrets stored in the host secret store.

3. Mutable admin UI state persisted in Postgres.

### 16.1 Per-deployment YAML

Example:

```yaml

deployment:

  name: dsi-devhouse-pilot

  mode: standard_slack

  environment: pilot

slack:

  workspace_id: T_REPLACE

  app_id: A_REPLACE

  signing_secret_secret_name: slack/signing-secret

  bot_token_secret_name: slack/bot-token

  sender_presentation: bot_header

teams:

  tenant_id: REPLACE

  app_id: REPLACE

  bot_id: REPLACE

  client_secret_secret_name: teams/client-secret

identity:

  default_policy: display_fallback

  allow_display_only: true

  require_manual_approval_for_suggestions: true

channels:

  - pair_id: dev-main

    slack_channel_id: C_REPLACE

    teams_team_id: REPLACE

    teams_channel_id: REPLACE

    direction: bidirectional

    identity_policy: display_fallback

    status: active

features:

  public_channels: true

  private_channels: false

  threads: true

  files: false

  edits: false

  deletes: false

  reactions: false

retention:

  audit_log_days: 365

  relay_event_days: 90

  identity_observation_days: 365

```

### 16.2 Per-deployment secrets

* Slack signing secret.

* Slack bot token.

* Microsoft app/bot credentials.

* Database connection string.

* Blob storage credentials if file pipeline is enabled.

* Admin UI OAuth client credentials.

* JWT signing key.

* KMS key reference.

### 16.3 What stays in platform code

* Relay engine.

* Platform adapters.

* Identity service.

* Presentation renderer.

* Admin UI.

* Migrations.

* Audit logging.

* Signature/JWT verification.

* Retry logic.

* Health endpoints.

* Metrics.

* Default compliance profile.

---

## 17. Deployment Architecture

## 17.1 Default target: AWS

| Layer         | Service                    | Notes                                                     |

| ------------- | -------------------------- | --------------------------------------------------------- |

| Compute       | ECS Fargate                | Bridge container running relay API, admin UI, and workers |

| Database      | RDS Postgres               | Single-AZ acceptable for pilot; Multi-AZ for production   |

| Blob storage  | S3                         | Required when file relay is enabled                       |

| Secrets       | AWS Secrets Manager        | KMS-encrypted; rotation-capable                           |

| Networking    | VPC private subnets + ALB  | Public ingress only for verified webhooks and admin UI    |

| TLS/DNS       | ACM + Route 53             | Per-deployment subdomain                                  |

| Observability | CloudWatch + OpenTelemetry | Logs, metrics, traces                                     |

| IaC           | Terraform                  | Per-client config repo pins module version                |

## 17.2 Local development target

Docker Compose profile:

```text

bridge container

postgres

local secret provider

optional minio

dev tunnel endpoint

```

Local development must support:

* Slack Events API callback testing.

* Teams bot/event callback testing.

* DB migrations.

* Seed config.

* Smoke tests.

* Replay test fixtures.

## 17.3 Portability profile

The bridge depends on three abstracted interfaces:

| Interface    | AWS implementation  | Self-contained implementation                            |

| ------------ | ------------------- | -------------------------------------------------------- |

| SQL store    | RDS Postgres        | Postgres container or managed Postgres                   |

| Blob store   | S3                  | MinIO or compatible object store                         |

| Secret store | AWS Secrets Manager | File-backed/dev secret provider or client secret manager |

---

## 18. Security & Compliance

The bridge is engineered toward SOC2-aligned controls for Security, Availability, and Confidentiality. Formal attestation is a per-deployment business decision.

### 18.1 In transit

* TLS for all inbound and outbound production traffic.

* HSTS on admin UI.

* Validated webhook signatures/tokens.

* Replay windows on inbound platform events.

* Strict redirect and callback allowlists.

### 18.2 At rest

* RDS encryption.

* Encrypted backups.

* Secrets in managed secret store.

* KMS-backed encryption where available.

* No secrets in logs.

* No secrets in YAML.

* No raw message content stored by default.

### 18.3 Request integrity

Slack ingress:

* Verify signing secret signature.

* Enforce timestamp skew window.

* Deduplicate event IDs.

* Reject malformed payloads.

Teams ingress:

* Verify request token/JWT according to chosen Teams app/bot model.

* Enforce audience and issuer validation.

* Deduplicate event/activity IDs.

* Reject malformed payloads.

### 18.4 Admin UI security

* OAuth 2.0 with PKCE against operator IdP.

* Role-based access control.

* Default roles: `operator`, `viewer`.

* CSRF protection for mutations.

* Session timeout.

* Audit logging of every mutation.

* Sensitive values redacted in UI and logs.

### 18.5 Audit logging

Audit log records:

* Relay success.

* Relay failure.

* Dropped event.

* Unmapped channel.

* Unmapped user.

* Unmapped mention.

* Identity mapping created/updated/deleted.

* Channel mapping created/updated/deleted.

* Token refresh failure.

* Admin login/logout.

* Permission/config errors.

Audit log does not store raw message content by default.

### 18.6 Vulnerability management

* Container image scanning in CI.

* Dependency scanning.

* SBOM generation.

* Signed release images.

* Critical CVEs block release.

* Penetration test before first GA deployment.

* Security runbook included in handoff package.

---

## 19. Observability & Operations

### 19.1 Logs

* Structured JSON logs to stdout.

* No raw tokens.

* No raw secrets.

* Message body redaction by default.

* Correlation ID per relay event.

* Source platform, destination platform, channel pair, and status recorded.

### 19.2 Metrics

Required metrics:

* Relay success rate by direction.

* Relay latency p50/p95/p99 by direction.

* Queue depth.

* Dead-letter count.

* Adapter error rate.

* Token refresh failures.

* Unmapped channel count.

* Unresolved identity count.

* Unresolved mention count.

* Admin UI auth failures.

* DB connection pool saturation.

### 19.3 Health endpoints

| Endpoint        | Purpose                                         |

| --------------- | ----------------------------------------------- |

| `/health/live`  | Process is alive                                |

| `/health/ready` | DB, secret provider, and adapters are reachable |

| `/metrics`      | Prometheus-format metrics                       |

| `/version`      | Build, git SHA, schema version, config hash     |

### 19.4 Default alerts

* Relay error rate > 1% over 5 minutes.

* Relay latency p99 > 10 seconds over 5 minutes.

* Queue depth above configured threshold.

* Dead-letter count increases.

* Adapter unreachable for more than 2 minutes.

* OAuth/token refresh failure.

* DB connection exhaustion.

* Unresolved mention rate spike.

* Repeated invalid webhook signatures.

### 19.5 Runbooks

Delivered runbooks:

* Initial install.

* Slack app creation and installation.

* Teams app/bot creation and installation.

* Sandbox setup.

* Channel pair creation.

* Identity mapping.

* CSV identity import/export.

* Token rotation.

* Smoke testing.

* Failed relay triage.

* Dead-letter replay.

* User offboarding.

* Incident response.

* Client handoff.

---

## 20. Feature Flags

Feature flags allow the bridge to ship a safe v1 while preserving later expansion.

```yaml

features:

  public_channels: true

  private_channels: false

  threads: true

  files: false

  edits: false

  deletes: false

  reactions: false

  slack_custom_sender: false

  proxy_identity_mode: false

  enterprise_identity_mode: false

```

Rules:

* `proxy_identity_mode` must be `false` in v1.

* `enterprise_identity_mode` must be `false` in v1.

* `slack_custom_sender` defaults to `false`.

* Private channels require explicit governance approval.

* Files require object storage and content validation.

* Edits/deletes require destination capability validation.

* Reactions are best-effort and must not imply native per-user fidelity in Standard Mode.

---

## 21. Risks & Mitigations

| Risk                                                | Likelihood |     Impact | Mitigation                                                                          |

| --------------------------------------------------- | ---------: | ---------: | ----------------------------------------------------------------------------------- |

| Users expect native authorship                      |     Medium |     Medium | Set v1 fidelity contract clearly: F0/F1 only, not F2/F3                             |

| Ordinary Slack workspace lacks desired scopes       |     Medium |     Medium | Keep v1 scope minimal; support manual app invite to channels                        |

| Slack guest provisioning requested by client        |     Medium |     Medium | Position as future Enhanced Identity Mode                                           |

| Teams app/bot access model differs by tenant policy |     Medium |       High | Validate in sandbox; document admin consent requirements                            |

| Private channel data leakage                        |     Medium |       High | Defer or gate private channels behind explicit approval and app membership          |

| Relay loop creates message storm                    |     Medium |       High | Implement loop prevention and event dedupe from Phase 0                             |

| Identity mismatch causes incorrect mention          |     Medium |       High | Require admin approval for suggested mappings; audit every mapping change           |

| Unmapped mentions do not notify users               |       High | Low/Medium | Surface unresolved mention queue and metric; render clearly as plain text           |

| Vendor API rate limits                              |     Medium |     Medium | Backoff, queueing, dead-lettering, and rate-limit metrics                           |

| Bridge becomes accidental system of record          |        Low |     Medium | Redact message content; document Slack/Teams as canonical records                   |

| Operational ownership unclear after pilot           |       High |     Medium | Choose BitStorm-managed, client-managed AWS, or self-hosted before GA               |

| Future Enterprise Mode complexity bleeds into v1    |     Medium |     Medium | Keep proxy/guest features behind explicit future feature flags and separate backlog |

---

## 22. Roadmap & Phasing

## Phase -1 — Sandbox and API Validation

Goal: validate the platform shape before building production features.

Deliverables:

* Standard Slack sandbox workspace.

* Microsoft 365 / Teams developer tenant.

* Slack app install path.

* Teams app/bot install path.

* Slack → bridge webhook validation.

* Teams → bridge ingress validation.

* Slack outbound post.

* Teams outbound post.

* Initial permission matrix.

* Updated install runbook.

* API capability matrix for messages, threads, mentions, files, edits, deletes, reactions.

Exit criteria:

* Slack message can be received and verified.

* Teams message can be received and verified.

* Bridge can post to Slack as app/bot.

* Bridge can post to Teams as app/bot.

* Required scopes/permissions are documented.

* Any blocking platform constraints are captured.

---

## Phase 0 — Standard Slack MVP

Goal: prove one-direction relay and core trust boundaries.

Scope:

* Slack → Teams.

* Single public channel pair.

* Plain text.

* Basic sender attribution.

* Manual YAML channel map.

* Manual seed identity map.

* Slack signature verification.

* Teams outbound post.

* Postgres migrations.

* `channel_map`.

* `message_map`.

* `identity_map`.

* `audit_log`.

* Deduplication.

* Loop prevention.

* Docker Compose local profile.

* Smoke test.

Exit criteria:

* Slack `#bridge-dev` message appears in Teams `bridge-dev`.

* Source and destination IDs are persisted.

* Duplicate Slack events do not duplicate Teams messages.

* Invalid Slack signatures are rejected.

* Unmapped Slack channels are dropped with audit entries.

* Unmapped Slack users relay in display-only mode.

* Restarting the bridge does not lose mapping state.

---

## Phase 1 — Bidirectional Relay + Admin UI

Goal: make the bridge operationally usable.

Scope:

* Teams → Slack relay.

* Bidirectional public-channel relay.

* Thread mapping.

* Admin UI v1.

* Channel mapping UI.

* Identity mapping UI.

* Unresolved identity queue.

* Unresolved mention queue.

* CSV identity import/export.

* Audit log viewer.

* Health dashboard v1.

* Retry queue.

* Dead-letter queue.

* Basic metrics.

Exit criteria:

* Messages relay both directions.

* Threads are coherent both directions.

* Admin can create/pause/delete channel pairs.

* Admin can create/edit/suspend identity mappings.

* Admin can approve suggested mappings.

* Unmapped users do not block message relay.

* Unmapped mentions are visible in admin UI.

* Retry and DLQ behavior is observable.

---

## Phase 2 — Rich Relay

Goal: improve collaboration fidelity while staying within Standard Slack Mode.

Candidate scope:

* File/image attachments.

* Private channels with explicit governance.

* Message edits where supported.

* Message deletes where supported.

* Reactions where supported.

* Richer Slack block rendering.

* Richer Teams card rendering.

* Attachment size/MIME controls.

* Optional malware scan hook.

* Config reload.

* Alerting defaults.

Exit criteria:

* File behavior is documented and tested.

* Private-channel behavior is documented and tested.

* Edits/deletes have clear supported/unsupported behavior.

* Reactions are explicitly labeled best-effort.

* Health dashboard and alerts are usable by an operator.

---

## Phase 3 — Production Hardening

Goal: prepare first GA deployment.

Scope:

* AWS Terraform module.

* ECS/RDS/S3/Secrets Manager production profile.

* Security review.

* Penetration test.

* Token rotation runbook.

* Incident response runbook.

* Backup/restore validation.

* Disaster recovery targets.

* Release tagging.

* SBOM and image signing.

* Client handoff documentation.

* Operator RACI.

Exit criteria:

* Deployment can be recreated from Terraform and config.

* Restore procedure is tested.

* Token rotation is tested.

* Security findings are resolved or accepted.

* Runbooks are complete.

* Operational owner is assigned.

* GA cut is approved.

---

## Phase 4 — Enhanced Identity Mode

Goal: add higher-fidelity identity automation for customers whose platform plans support it.

Candidate scope:

* Slack Enterprise Grid support.

* Slack admin API support.

* Slack guest provisioning.

* Slack SCIM integration.

* Teams guest provisioning.

* Directory sync.

* Proxy identity lifecycle.

* Native/proxy authorship experiments.

* Stronger offboarding automation.

* Enterprise compliance controls.

This phase is demand-driven and not part of the first DSI ↔ DevHouse v1 delivery.

---

## 23. Acceptance Criteria for v1 GA

v1 GA requires:

1. No Slack Enterprise Grid requirement.

2. Successful install into ordinary Slack workspace.

3. Successful install into Microsoft Teams tenant.

4. Bidirectional public-channel message relay.

5. Thread mapping.

6. Manual channel mapping in admin UI.

7. Manual identity mapping in admin UI.

8. Display-only fallback for unmapped users.

9. Plain-text fallback for unmapped mentions.

10. Audit logging for relay and admin events.

11. Loop prevention.

12. Retry and dead-letter handling.

13. Health checks and basic metrics.

14. Docker Compose development profile.

15. AWS deployment profile.

16. Operator runbooks.

17. Security review complete.

18. Known limitations documented.

---

## 24. Known v1 Limitations

The following limitations are acceptable in v1 and must be documented clearly:

* Relayed messages are technically authored by the bridge app/bot.

* Originating humans are represented through display attribution, not native authorship.

* Slack guest users are not created.

* Teams guest users are not created.

* Unmapped users may participate in display-only mode.

* Unmapped mentions do not notify destination users.

* Reactions may not preserve native per-user identity.

* Edits/deletes may be limited by platform semantics.

* Private channels may require explicit app invitation and additional scopes.

* The bridge is not a compliance archive.

* Slack/Teams native retention and eDiscovery remain authoritative.

---

## 25. Open Questions

| Question                                                                           | Owner               | Needed By                 |

| ---------------------------------------------------------------------------------- | ------------------- | ------------------------- |

| Final Teams ingress model: RSC, bot events, Graph change notifications, or hybrid? | Engineering         | Phase -1                  |

| Final Teams outbound model: bot post, proactive message, or other supported path?  | Engineering         | Phase -1                  |

| Should private channels be v1.0, v1.1, or Phase 2 only?                            | Product + Security  | Phase 1                   |

| Should Slack customized sender display be allowed as an opt-in setting?            | Product + Security  | Phase 2                   |

| Are file/image attachments required for the DSI ↔ DevHouse pilot?                  | Client/Product      | Phase 1                   |

| What are pilot RPO/RTO targets?                                                    | Operations          | Phase 3                   |

| Who operates GA: BitStorm, DSI, DevHouse, or shared?                               | Business/Operations | Phase 3                   |

| Does DSI require formal compliance attestation or only SOC2-aligned controls?      | Business/Security   | Phase 3                   |

| What is the commercial SKU/pricing model?                                          | BitStorm            | Before external packaging |

---

## 26. Appendix A — Glossary

| Term                         | Definition                                                                                                        |

| ---------------------------- | ----------------------------------------------------------------------------------------------------------------- |

| **Adapter**                  | Platform-specific code that translates between bridge events and Slack/Teams APIs.                                |

| **Bridge pair**              | A configured mapping between one Slack channel and one Teams channel.                                             |

| **Display fidelity**         | Relayed message clearly shows originating human, but destination platform technical author is the bridge app/bot. |

| **Enhanced Identity Mode**   | Future mode that may use enterprise/admin APIs, guest provisioning, SCIM, or proxy identities.                    |

| **Identity map**             | Canonical table that maps a human across Slack and Teams.                                                         |

| **Identity observation**     | A platform identity the bridge has seen but may not have mapped yet.                                              |

| **Native identity fidelity** | Destination platform treats the source human as a real destination-platform user.                                 |

| **Proxy identity**           | A guest or managed account created on the destination platform to represent a source-platform user.               |

| **Relay**                    | Movement of a message event from one platform to the other.                                                       |

| **Standard Slack Mode**      | v1 mode requiring only an ordinary Slack workspace app install, not Enterprise Grid.                              |

---

## 27. Appendix B — Key Changes from v0.1

| Area                      | v0.1                                           | v0.2                                                    |

| ------------------------- | ---------------------------------------------- | ------------------------------------------------------- |

| Slack requirement         | Assumed Enterprise Grid for guest provisioning | No Enterprise Grid requirement in v1                    |

| Identity model            | Per-user proxy via Slack guests + Teams guests | Manual identity mapping + display attribution           |

| Slack guest provisioning  | In scope                                       | Deferred                                                |

| Slack admin scopes        | Included                                       | Removed from v1                                         |

| SCIM                      | Part of lifecycle story                        | Deferred                                                |

| Native authorship         | Implied by proxy identity model                | Not promised in v1                                      |

| Fidelity language         | “Full fidelity”                                | Explicit F0/F1/F2/F3 fidelity contract                  |

| Admin UI identity actions | Reprovision/suspend/restore proxy              | Map, approve, mark display-only, suspend mapping        |

| Slack compatibility       | Enterprise-oriented                            | Ordinary Slack workspace first                          |

| Product posture           | Full-fidelity enterprise bridge                | Standard bridge first, Enhanced Identity Mode later     |

| Sandbox plan              | Not explicit                                   | Standard Slack sandbox + M365 developer tenant required |

```

