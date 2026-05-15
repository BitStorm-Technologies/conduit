# Deployment setup runbook

Brings a Conduit deployment from "values file exists" to "bridge bot installed, credentials captured, smoke tests pass against the real platforms." Use this for every deployment — BitStorm internal sandbox, client pilots, client production. Substitutions to the variables in this runbook come from `deployments/<deployment-name>.values.yaml`.

This runbook is the script for Story -1.8 (Phase -1 exit demo) when run against the BitStorm sandbox.

## Conventions used below

- `$DEPLOYMENT` — the deployment slug (e.g. `bitstorm-sandbox`, `dsi-devhouse-pilot`)
- `$TUNNEL_HOST` — the public hostname (no scheme, no path) — same as `tunnel_host` in the values file
- `$WORKSPACE` — the Slack workspace name — same as `slack_workspace_name` in the values file
- `$VAULT` — where the operator stores secrets — same as `secrets_vault` in the values file

The worked example throughout uses `$DEPLOYMENT = bitstorm-sandbox`. Substitute your own values when running this for a real client deployment.

## Prereqs

- `deployments/$DEPLOYMENT.values.yaml` exists and every field that doesn't have a `REPLACE-WITH-*` sentinel is filled in
- BitStorm 1Password vault access (or the client's equivalent — captured in `$VAULT`)
- A way to expose `http://localhost:8080` to the internet (see `deploy/tunnel/README.md`)
- For the BitStorm sandbox specifically: the Slack workspace `bitstorm-bridge-standard-sandbox` already exists

---

## Part 0 — Render

Whenever a values file changes, re-render:

```bash
uv run python scripts/render_deployment.py $DEPLOYMENT
```

Output lands in `build/$DEPLOYMENT/`. Re-run after filling in any `REPLACE-WITH-*` sentinel in the values file.

---

## Part 1 — Tunnel up

Pick Path A (quick tunnel) for the first pass; switch to Path B once you're sick of re-pasting URLs:

```bash
docker run --rm --network host cloudflare/cloudflared:latest tunnel --url http://localhost:8080
```

Note the `https://<random>.trycloudflare.com` hostname. Put it into `deployments/$DEPLOYMENT.values.yaml` as `tunnel_host` (bare hostname, no scheme) and re-render.

Start the bridge in another terminal:

```bash
docker compose up bridge postgres
```

Confirm `https://$TUNNEL_HOST/health/live` returns 200 from your browser before continuing.

---

## Part 2 — Slack provisioning (Story -1.2 for the sandbox)

### 2.1 Verify workspace state

In `$WORKSPACE`:
- The channels you intend to bridge exist (sandbox: `#bridge-dev` and `#bridge-noise`)
- At least 2 test users are members of those channels
- Workspace admin password + recovery email are filed in `$VAULT`

### 2.2 Create the Slack app from the rendered manifest

1. https://api.slack.com/apps → **Create New App** → **From a manifest**
2. Pick the target workspace (`$WORKSPACE`)
3. Paste the contents of `build/$DEPLOYMENT/slack/app-manifest.yaml`
4. **Next** → **Create**

If Slack rejects the manifest because `request_url` isn't reachable, the tunnel isn't up — fix that first.

### 2.3 Install + capture creds

1. App sidebar → **Install App** → **Install to Workspace** → Allow
2. Copy the **Bot User OAuth Token** (`xoxb-...`) — this is `slack.bot_token`
3. Sidebar → **Basic Information** → **App Credentials**:
   - **Signing Secret** → `slack.signing_secret`
   - **Client ID** → `slack.client_id`
   - **Client Secret** → `slack.client_secret`
4. Write all four into the deployment's secret store. For dev that's `secrets.dev.yaml`; for production it's AWS Secrets Manager under the names referenced in `config.yaml`.
5. File the same four into `$VAULT`.

### 2.4 Invite the bot to channels

In Slack: `/invite @<bot_display_name>` in every channel the bridge will read or post to. Without this, the bot won't receive `message.channels` events even though it's subscribed.

### 2.5 Smoke test

```bash
docker compose restart bridge
uv run pytest tests/smoke/slack_hello_world.py -v
```

Inbound: type a message in a bridged channel. Watch `docker compose logs -f bridge` for a `slack_event_received` log line with a verified signature.

Outbound (sandbox example — `C_BRIDGE_DEV_ID` is the channel ID from Slack):

```bash
uv run python -c "
import asyncio
from bridge.slack_adapter import SlackAdapter
from bridge.config import get_secrets

async def main():
    s = get_secrets()
    a = SlackAdapter(
        signing_secret=s.get_secret('slack.signing_secret'),
        bot_token=s.get_secret('slack.bot_token'),
    )
    ok, ts = await a.post_message(channel_id='C_BRIDGE_DEV_ID', text='hello from Conduit')
    print('ok=', ok, 'ts=', ts)

asyncio.run(main())
"
```

Slack side done when:
- All four secrets live in the deployment's secret store and `$VAULT`
- Outbound post lands in the target channel
- Inbound message generates a verified-signature log line at `/slack/webhook`

---

## Part 3 — Teams provisioning (Story -1.3 for the sandbox)

### 3.1 Provision the M365 tenant

For dev/sandbox deployments — sign up for the M365 Developer Program and provision an instant sandbox:

1. https://developer.microsoft.com/microsoft-365/dev-program → **Join now**
2. Pick **Instant sandbox** (24-user tenant, 90-day renewable)
3. Note the tenant domain (e.g., `bitstormconduit.onmicrosoft.com`)
4. File admin credentials in `$VAULT`

For client deployments — the tenant already exists. Capture its tenant ID and the appropriate admin contact in `$VAULT`.

### 3.2 Provision team + channels

Log in as a tenant test user (or designated bridge operator account) and:

1. Open Teams web app
2. **Teams** sidebar → **Join or create a team** → **Create team** → **From scratch** → **Private**
3. Name the team (sandbox: `BitStorm Bridge Sandbox`)
4. Add a second user as a member
5. In the new team → **⋯** → **Add channel** for each bridged channel (sandbox: `bridge-dev`, `bridge-noise`)

### 3.3 Register Entra ID app + Azure Bot

In the Azure portal, signed in as a tenant admin:

1. **Microsoft Entra ID** → **App registrations** → **New registration**
   - Name: pick something matching `app_display_name` from the values file (sandbox: `Conduit Bridge Bot`)
   - Account types: **Multitenant**
   - Redirect URI: leave blank
   - **Register**
2. Copy **Application (client) ID** — this is `entra_app_id` in the values file AND `teams.app_id` in the secret store
3. Copy **Directory (tenant) ID** — this is `teams.tenant_id` in the secret store
4. Left sidebar → **Certificates & secrets** → **New client secret** → 24 months → **Add**
5. Copy the secret **Value** immediately — this is `teams.app_password` in the secret store
6. Search → **Azure Bot** → **Create**:
   - Bot handle: matches `app_display_name`
   - Pricing tier: **F0 (Free)**
   - Type of app: **Multi Tenant**
   - App ID: paste `entra_app_id`
   - **Review + create**
7. After creation → **Configuration** → **Messaging endpoint** = `https://$TUNNEL_HOST/api/webhooks/teams` → **Apply**
8. **Channels** → **Microsoft Teams** → accept terms → **Apply**

Now update `deployments/$DEPLOYMENT.values.yaml`:

- Set `entra_app_id` to the Application (client) ID
- Generate a fresh UUID for `teams_app_uuid` (`python -c "import uuid; print(uuid.uuid4())"`)

Re-render: `uv run python scripts/render_deployment.py $DEPLOYMENT`

### 3.4 Write Teams creds

In the deployment's secret store:

```yaml
teams:
  app_id: "<Application (client) ID>"
  app_password: "<client secret Value>"
  tenant_id: "<Directory (tenant) ID>"
```

File the same three in `$VAULT`.

### 3.5 Build + sideload the Teams app

See `deploy/teams/README.md`. Summary:

1. The rendered manifest is at `build/$DEPLOYMENT/teams/manifest.json`
2. Drop in `color.png` (192×192) and `outline.png` (32×32) — BitStorm brand assets live in `~/src/clients/bitstorm/brand.bitstormtech.com/public/bitstorm/`; client deployments supply their own
3. `cd build/$DEPLOYMENT/teams && zip conduit-bridge.zip manifest.json color.png outline.png`
4. Teams → **Apps** → **Manage your apps** → **Upload an app** → **Upload a custom app** → pick the zip
5. Add to the target team

### 3.6 Smoke test

```bash
docker compose restart bridge
uv run pytest tests/smoke/ -v -k teams
```

Inbound: type a message in a bridged Teams channel. Logs should show `teams_message_received` with a verified token.

Outbound: cribbing the Story -1.4 spike — there should already be a CLI helper. If not, use the Teams SDK directly via the `TeamsSDKApp` instance.

Teams side done when:
- All three Teams creds in the deployment's secret store and `$VAULT`
- The bot appears in the target team
- Inbound message generates a verified-token log line at `/api/webhooks/teams`
- Outbound post lands in the target channel

---

## Worked example — BitStorm sandbox

| Variable | Value |
|----------|-------|
| `$DEPLOYMENT` | `bitstorm-sandbox` |
| `$WORKSPACE` | `bitstorm-bridge-standard-sandbox` |
| `$VAULT` | `1Password / BitStorm / Conduit sandbox` |
| Slack channels | `#bridge-dev`, `#bridge-noise` |
| Teams team | `BitStorm Bridge Sandbox` |
| Teams channels | `bridge-dev`, `bridge-noise` |

The values file is `deployments/bitstorm-sandbox.values.yaml`. Fill in `tunnel_host`, `teams_app_uuid`, and `entra_app_id` as you proceed.

---

## What's next

With Slack and Teams provisioned, the unblocked Phase -1 stories are -1.6 (permissions matrix), -1.7 (API capability matrix), and -1.8 (record the demo using this runbook against the BitStorm sandbox). Then Epic 0.
