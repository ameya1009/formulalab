# Security Policy

## Reporting a Vulnerability
Please report security issues privately via email (`ameyakshirsagar02@gmail.com`) rather than filing a public issue.

## Security Practices
- Environment secrets are loaded exclusively via `.env` (never committed; see `.env.example`).
- Docker container runs as a dedicated non-root user (`appuser`).
- CI runs `ruff check`, `pytest`, and frontend production build verification on every push.
- Research-only safety disclaimers prevent misrepresenting computational checks as certified regulatory clearance.
