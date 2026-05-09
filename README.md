# Conduit

Slack ↔ Teams Messaging Bridge

## Description

Conduit is a bidirectional messaging bridge that connects Slack and Microsoft Teams, allowing cross-platform communication in real-time. Messages posted in a Slack channel are relayed to a Teams channel, and vice versa, with sender attribution and identity mapping.

## Version

Version: 0.1.0

## Development

### Prerequisites

- Python 3.12+
- uv (package manager)

### Setup

```bash
# Install dependencies
uv sync

# Create config files
cp config.example.yaml config.yaml
cp secrets.example.yaml secrets.dev.yaml
# Edit secrets.dev.yaml with your actual secrets

# Run database migrations
uv run alembic upgrade head

# Start development server
uv run uvicorn bridge.main:app --reload
```

### Local Development with Docker

```bash
# Start all services (bridge + PostgreSQL)
docker compose up

# Start with Cloudflare tunnel for public ingress
docker compose --profile tunnel up
```

### Health Checks

- Liveness: `GET /health/live` - Returns 200 if the app is running
- Readiness: `GET /health/ready` - Returns 200 with database and secret store status

## Documentation

- **User Stories**: `docs/USER_STORIES.md`
- **System Design**: `docs/SYSTEM_DESIGN.md`
- **Product Requirements**: `docs/CrossPlatformMessagingBridge.md`
- **Runbooks**: `runbooks/`

## License

Copyright © 2026 BitStorm Technologies. All rights reserved.