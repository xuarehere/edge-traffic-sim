# SUMO + HeteroGNN-MARL Edge Simulation Engine

Containerized SUMO + TraCI + Ray/RLlib inference engine (`step600` checkpoint) over a 2×3 six-junction network (`nt1`–`nt6`).

## Quick Docker Verification (Linux / ARM64)

```bash
docker compose build
docker compose run --rm sumo doctor
docker compose run --rm sumo demo
```

## Supported Parameters

- `--profile`: `baseline`, `cav_0.0`..`cav_1.0`, `demand_0.2`..`demand_1.4`
- `--signal-policy`: `rl_heterognn`, `max_pressure`, `fixed_time`
- `--routing-mode`: `rl_dynamic`, `static_route`
- `--rl-objective`: `max_efficiency`, `balanced`, `eco_platoon`
- `--incident-node`: `none`, `nt1`..`nt6`
- `--episodes`: `1`..`4`, `--seed`: `0`..`2147483647`, `--fps`: `5`..`15`
