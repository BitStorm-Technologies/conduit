# Local tunnel for Slack/Teams webhooks

Slack and Teams both need a public HTTPS URL to deliver webhooks. Two paths:

## Path A — Quick tunnel (fastest, ephemeral hostname)

Best for the first sandbox bring-up. No Cloudflare account needed. Hostname changes on every restart.

```bash
# In a separate terminal — runs in foreground
docker run --rm --network host cloudflare/cloudflared:latest \
  tunnel --url http://localhost:8080
```

Watch stdout for a line like:

```
Your quick Tunnel has been created! Visit it at:
https://<random-words>.trycloudflare.com
```

Use that hostname for the Slack manifest's `request_url` + `redirect_url` and the Teams bot messaging endpoint. **Every restart changes the hostname**, so update Slack/Teams config when it does.

## Path B — Named tunnel (stable hostname, e.g. conduit-dev.bitstormtech.com)

Use this once you're tired of re-entering URLs. Requires a Cloudflare account with the bitstormtech.com zone.

1. Install cloudflared on the host: `brew install cloudflared` or download from https://github.com/cloudflare/cloudflared/releases
2. `cloudflared tunnel login` — auth against the BitStorm Cloudflare account
3. `cloudflared tunnel create conduit-dev` — creates a tunnel + dumps credentials JSON to `~/.cloudflared/<uuid>.json`
4. `cloudflared tunnel route dns conduit-dev conduit-dev.bitstormtech.com` — adds the DNS record
5. Copy `~/.cloudflared/<uuid>.json` to `./tunnel-credentials.json` in this repo (gitignored)
6. `cp tunnel.example.yaml tunnel.yaml` and confirm paths match
7. `docker compose --profile tunnel up`

The hostname is now stable across restarts.

## Webhook paths to register

| Platform | Path |
|----------|------|
| Slack Events API | `https://<host>/slack/webhook` |
| Slack OAuth redirect | `https://<host>/slack/oauth/callback` |
| Teams Bot messaging endpoint | `https://<host>/api/webhooks/teams` |
