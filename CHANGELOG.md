# Changelog

All notable changes to Conduit are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Deployment provisioning scaffold: `deploy/` templates + `deployments/<name>.values.yaml` per-deployment values + `scripts/render_deployment.py` renderer. Honors PRD §3 single-tenant-per-deployment model — one codebase, N rendered deployments. See `deploy/README.md`.
- `deployments/bitstorm-sandbox.values.yaml` — BitStorm internal sandbox values
- `deployments/example.values.yaml` — canonical values file shape for new deployments
- `docs/runbooks/deployment-setup.md` — deployment-agnostic Slack + Teams provisioning runbook (worked example: BitStorm sandbox)
- `deploy/slack/README.md`, `deploy/teams/README.md`, `deploy/tunnel/README.md` — per-platform provisioning notes
- `tunnel.example.yaml` — Cloudflare named-tunnel config template
- ✅ Slack SDK spike complete (Story -1.5) — validated OAuth flow, webhook verification, event parsing, loop prevention
- Slack adapter implementation with AsyncWebClient integration (`src/bridge/slack_adapter.py`)
- Slack webhook routes updated to use SignatureVerifier from slack-sdk
- Smoke test suite for Slack SDK (10 tests passing)
- Slack SDK cheat sheet (`docs/spikes/SLACK-SDK-CHEAT-SHEET.md`)
- Story -1.5 completion summary (`docs/spikes/STORY_-1.5-COMPLETION-SUMMARY.md`)
- ✅ Teams SDK Python migration complete (Story -1.4B) — replacing deprecated Bot Framework
- Teams adapter using `microsoft-teams-apps` and `microsoft-teams-api` v2.0.0
- Smoke tests for Teams SDK integration (9 tests passing)
- FastAPIAdapter integration with existing FastAPI app
- **Course correction documentation:** Teams SDK Python evaluation after discovering Bot Framework deprecation (May 10, 2026)
- **Critical finding:** Bot Framework SDK archived, no support tickets accepted after Dec 31, 2025
- Migration documentation: `docs/spikes/teams-sdk-critical-update.md`, `teams-sdk-v2-evaluation.md`, `story_-1.4b-action-plan.md`, `DAY2-COMPLETION-SUMMARY.md`
- Teams SDK cheat sheet: `docs/spikes/TEAMS-SDK-CHEAT-SHEET.md`
- ✅ ADR-003 v0.3 architecture decision record documenting Teams SDK selection
- Architecture documentation directory with ADR tracking (`docs/architecture/`)
- Webhook routes for Slack (`/slack/webhook`, `/slack/install`, `/slack/oauth/callback`)
- Custom exceptions: `TransientError`, `PermanentError`, `BridgeError`, and platform-specific errors
- ~~Python Bot Framework SDK integration (botbuilder-* packages 4.17.1)~~ *(Deprecated and removed - see migration notes)*
- ~~TeamsAdapter prototype with CloudAdapter-based JWT verification~~ *(Removed - replaced with Teams SDK)*
- ~~Smoke test suite validating Bot Framework integration~~ *(Removed - replaced with Teams SDK tests)*
- ✅ ADR-003 v0.3: Teams SDK Python with FastAPIAdapter — Replaced deprecated Bot Framework recommendation
- ADR-003 v0.3: `docs/architecture/ADR-003.md` — Complete documentation of Teams SDK decision

### Changed
- Updated pyproject.toml: removed `botbuilder-*`, added `microsoft-teams-apps` and `microsoft-teams-api`
- Python 3.12 project structure with `uv` package manager
- FastAPI application factory with health endpoints (`/health/live`, `/health/ready`, `/`)
- Pydantic configuration models with nested config support (`BridgeConfig`, `DatabaseConfig`, `SecretStoreConfig`, etc.)
- Secret store abstraction supporting File, Environment, and AWS Secrets Manager backends
- SQLAlchemy async engine and session management
- Alembic database migration configuration with placeholder migration
- Structured logging with structlog (JSON/text format)
- Dockerfile using python:3.12-slim base image
- Docker Compose services: bridge, postgres, cloudflared
- Configuration templates (`config.example.yaml`, `secrets.example.yaml`)
- `.gitignore` protecting secrets and build artifacts
- README.md with setup instructions
- Documentation: PRD, System Design, User Stories

### Changed
- ✅ **Teams SDK migration complete:** Replaced Bot Framework v4 with Microsoft Teams SDK Python (microsoft-teams-apps, microsoft-teams-api)
 - Bot Framework SDK v4 was archived by Microsoft on December 31, 2025
 - Teams SDK Python is now the strategic direction and is Generally Available
- Updated pyproject.toml with Teams SDK packages
- Removed duplicate package entries
- Teams adapter renamed from `teams_adapter_v2.py` to `teams_adapter.py`
- Archived deprecated Bot Framework code to `docs/spikes/deprecated/`
- Python 3.12 project structure with `uv` package manager

### Deprecated
- **Bot Framework SDK v4:** Archived by Microsoft, no support after Dec 31, 2025
  - Package: `botbuilder-*` (4.17.1)
  - Status: Deprecated, switching to `microsoft-teams-apps`
  - Docs: [teams-sdk-critical-update.md](docs/spikes/teams-sdk-critical-update.md)

### Removed
- N/A

### Fixed
- N/A

### Security
- Reviewed Bot Framework deprecation timeline (Dec 31, 2025) - validated need to migrate to Teams SDK

---

## [0.1.0] - TBD

### Added
- Initial release planned after Epic 1 completion

---

[Unreleased]: https://github.com/BitStorm-Technologies/conduit/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/BitStorm-Technologies/conduit/releases/tag/v0.1.0