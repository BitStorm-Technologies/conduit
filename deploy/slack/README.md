# Slack app provisioning

The Slack manifest is templated. To produce a paste-ready manifest for a deployment:

1. Make sure `deployments/<name>.values.yaml` has a real value for `tunnel_host` (the public hostname where the bridge is reachable).
2. Render:

   ```bash
   uv run python scripts/render_deployment.py <name>
   # writes build/<name>/slack/app-manifest.yaml
   ```

3. Create the app:
   - https://api.slack.com/apps → **Create New App** → **From a manifest**
   - Pick the target workspace
   - Paste the contents of `build/<name>/slack/app-manifest.yaml`
   - **Next** → **Create**

If Slack rejects the manifest because the `request_url` isn't reachable, the tunnel isn't up — start it first. Slack hits the URL with a `url_verification` challenge during manifest validation.

## After creation

The manifest is the **shape** of the app. You still have to install it to capture credentials:

- Left sidebar → **Install App** → **Install to Workspace** → Allow
- Copy **Bot User OAuth Token** (`xoxb-...`) → secret store as `slack.bot_token`
- Sidebar → **Basic Information** → **App Credentials**:
  - **Signing Secret** → `slack.signing_secret`
  - **Client ID** → `slack.client_id`
  - **Client Secret** → `slack.client_secret`

In Slack, invite the bot to each mapped channel: `/invite @<bot display name>`. Without this, the bot won't receive `message.channels` events even though it's subscribed.
