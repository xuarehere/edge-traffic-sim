# App 2: Headless A/B Policy & Sensitivity Matrix CLI (`apps/ab-benchmark-cli`)

Second independent application built on the shared `skeleton/` (`edge_portal_core`) foundation for batch policy evaluation across CAV penetration rates, demand multipliers, and junction bottleneck injections (`nt1`..`nt6`).

## Quick Start

```bash
python apps/ab-benchmark-cli/cli.py --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```

Outputs `ab_matrix.json`, `ab_matrix.csv`, and `ab_scorecard.html`.
