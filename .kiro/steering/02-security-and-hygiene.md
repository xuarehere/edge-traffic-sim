---
inclusion: always
---

# Security, Secret Hygiene & Read-Only MCP Rules

1. Never commit real LAN IPs (`10.x`, `192.168.x`), PATs, cookies, or local filesystem user paths (`D:\py\...`, `/home/<user>/`). Use RFC 5737 (`192.0.2.x`) placeholders and gitignored `*.local.json`.
2. Any config exposed via API or MCP must pass through `skeleton.config.redact_secrets()`.
3. `skeleton/mcp_server.py` is strictly read-only. Never expose mutating shell or Docker tools through MCP.
