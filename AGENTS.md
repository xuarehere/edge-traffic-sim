# AGENTS.md — Repository Guardrails

This file defines vendor-neutral engineering rules for autonomous coding agents working in `edge-traffic-sim`.

1. **Scope Boundary**: Keep `apps/traffic-sim-portal/` strictly focused on **Login/Auth**, **Platform Overview & Status**, and **Traffic Micro-Simulation Control**. Do not introduce unrelated perception, region-counting, or hardware benchmark tabs.
2. **Skeleton Crew Dual-App Contract**: Both `apps/traffic-sim-portal/` and `apps/ab-benchmark-cli/` must reuse shared logic from `skeleton/` rather than duplicating auth, config, simulation contracts, or A/B math.
3. **Secret & PII Safety**:
   - Never commit real LAN IPs, tokens, or local user directories.
   - Never execute `git remote -v` or `git config -l` in logged scripts.
   - Always pass public config snapshots through `skeleton.config.redact_secrets()`.
4. **Read-Only MCP**: Keep `skeleton/mcp_server.py` strictly read-only.
5. **Verification Gate**: Before committing, run:
   - `python -X utf8 -m unittest discover -s tests -p "test_*.py" -v`
   - Secret hygiene & i18n parity checks.
