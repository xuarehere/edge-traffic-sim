---
inclusion: always
---

# EdgeTrafficSim Architecture & Scope Invariants

1. **Strict Scope Boundary**: The web portal (`apps/traffic-sim-portal/`) exposes **only** Login/Auth, Platform Overview & Status, and Traffic Micro-Simulation Control. Do not re-introduce camera perception, region counting, or Hailo NPU modules.
2. **Skeleton Crew Dual-App Contract**: Both `apps/traffic-sim-portal/` and `apps/ab-benchmark-cli/` must import shared auth, config, simulation contracts, and sandbox execution from `skeleton/`.
3. **Zero-Login Judge Readiness**: Always preserve `--demo` cross-platform sandbox support so reviewers on Windows, macOS, and Linux can evaluate all workflows without Docker or ARM64 hardware.
