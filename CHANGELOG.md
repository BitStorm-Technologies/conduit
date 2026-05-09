# Changelog

All notable changes to Conduit are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Repo scaffold for Conduit project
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
- N/A

### Deprecated
- N/A

### Removed
- N/A

### Fixed
- N/A

### Security
- N/A

---

## [0.1.0] - TBD

### Added
- Initial release planned after Epic 1 completion

---

[Unreleased]: https://github.com/BitStorm-Technologies/conduit/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/BitStorm-Technologies/conduit/releases/tag/v0.1.0