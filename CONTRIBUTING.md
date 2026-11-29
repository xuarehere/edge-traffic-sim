# Contributing to EdgeTrafficSim

Thank you for helping improve **EdgeTrafficSim**!

## Development Setup

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install fastapi uvicorn pydantic httpx
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

## Engineering & Security Guidelines

1. **Preserve Scope Discipline**: App 1 (`apps/traffic-sim-portal/`) strictly covers Login, Platform Overview & Status, and Traffic Micro-Simulation Control. Keep shared primitives inside `skeleton/`.
2. **Bilingual Parity**: Update both `apps/traffic-sim-portal/static/i18n/en.json` and `zh-CN.json` together, keeping identical keys and `{placeholder}` tokens.
3. **Secret Hygiene**: Never commit real LAN IPs, PATs, or local filesystem user paths. Use RFC 5737 (`192.0.2.x`) placeholders and gitignored `*.local.json`.
4. **Pull Request Checks**: Ensure `unittest`, i18n parity, and secret hygiene checks pass before opening a PR.
