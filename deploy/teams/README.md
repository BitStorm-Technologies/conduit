# Teams app sideloading

The Teams manifest is templated. To produce a sideloadable package for a deployment:

1. Make sure `deployments/<name>.values.yaml` has real values for `teams_app_uuid` (a fresh UUID) and `entra_app_id` (from the Entra app registration).
2. Render the manifest:

   ```bash
   uv run python scripts/render_deployment.py <name>
   # writes build/<name>/teams/manifest.json
   ```

3. Drop two PNG icons next to the rendered manifest:

   ```bash
   cp ~/src/clients/bitstorm/brand.bitstormtech.com/public/bitstorm/bitfire.amber.png \
      build/<name>/teams/color.png      # must be 192×192
   # outline.png must be 32×32, transparent background, white silhouette
   ```

   Resize with ImageMagick if needed: `magick input.png -resize 192x192 color.png`

4. Build the package:

   ```bash
   cd build/<name>/teams
   zip conduit-bridge.zip manifest.json color.png outline.png
   ```

5. Sideload in Teams:
   - Open Teams in the target tenant
   - Apps → **Manage your apps** → **Upload an app** → **Upload a custom app**
   - Pick `conduit-bridge.zip`
   - Add to the target team → channel

If sideloading is blocked, an admin must enable "Upload custom apps" in the Teams admin center under **Teams apps → Setup policies → Global → Upload custom apps**. The M365 Developer tenant has it on by default.
