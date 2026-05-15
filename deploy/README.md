# Deployment provisioning

Conduit is single-tenant per deployment (PRD §3, §16.1). Each client deployment stands up its own Slack app, its own Teams bot, its own database, and its own secret store. This directory holds the **templates** that every deployment renders from; the **values** for each deployment live in `deployments/<name>.values.yaml` at the repo root.

## The pattern

```
deploy/                                 # templates (checked in)
├── slack/app-manifest.template.yaml
├── teams/manifest.template.json
└── tunnel/README.md

deployments/                            # per-deployment values (checked in, no secrets)
├── example.values.yaml                 # canonical shape with all variables
└── bitstorm-sandbox.values.yaml        # BitStorm's internal dev deployment

build/                                  # rendered output (gitignored)
└── <deployment-name>/
    ├── slack/app-manifest.yaml
    └── teams/manifest.json

scripts/render_deployment.py            # template + values → build/
```

Templates use `${var}` substitution. The renderer matches only braced placeholders so JSON Schema's `$schema` key survives untouched.

## Standing up a new deployment

1. Copy `deployments/example.values.yaml` to `deployments/<your-deployment>.values.yaml`. Fill in every field. Pick a stable kebab-case slug — it's also the build output directory name.
2. Render:

   ```bash
   uv run python scripts/render_deployment.py <your-deployment>
   ```

3. Use the rendered artifacts to provision the platform apps:
   - `build/<your-deployment>/slack/app-manifest.yaml` → paste into api.slack.com (see `deploy/slack/README.md`)
   - `build/<your-deployment>/teams/manifest.json` → package + sideload (see `deploy/teams/README.md`)
4. Capture the credentials Slack and Microsoft hand back into the deployment's secret store (file backend for dev, AWS Secrets Manager for production — selected via `secrets.backend` in `config.yaml`).
5. Point the bridge at the deployment's `config.yaml` (which references the secret names, not the values).

The end-to-end runbook is in `docs/runbooks/deployment-setup.md`.

## What's NOT templated and why

- **Webhook paths** (`/slack/webhook`, `/slack/oauth/callback`, `/api/webhooks/teams`) — the FastAPI app exposes these at fixed routes. They cannot vary per deployment.
- **Slack OAuth scopes** — fixed by PRD §15.1. Every deployment requests the same v1 scope set. If a deployment needs different scopes, the bridge code needs to change, not the manifest.
- **Slack bot events** — fixed by what the bridge subscribes to.
- **Teams bot permissions** — same story.

Things that change per deployment are platform identifiers (UUIDs, hostnames), branding (name, colors, developer URLs), and the secrets themselves. Nothing about the **bridge's behavior** varies per deployment outside of `config.yaml` (which is already deployment-agnostic).

## Where secrets live

Never in `deployments/*.values.yaml`. The values files hold names, IDs, and metadata — they're safe to commit. Real secrets (signing secrets, bot tokens, client secrets, Entra client secrets) go into the configured secret store:

- **dev:** `secrets.dev.yaml` (gitignored)
- **production:** AWS Secrets Manager via the `aws_secrets_manager` backend in `config.yaml`

The bridge runtime reads only from the secret store; it never reads `deployments/*.values.yaml`. The values file is provisioning-time scaffolding, not runtime config.
