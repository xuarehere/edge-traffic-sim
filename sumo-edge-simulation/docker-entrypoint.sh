#!/usr/bin/env bash
set -euo pipefail

export SUMO_HOME="${SUMO_HOME:-/usr/share/sumo}"
export PYTHONPATH="/app:${SUMO_HOME}/tools:${PYTHONPATH:-}"
CHECKPOINT_PATH="${CHECKPOINT_PATH:-/app/checkpoint/step600}"
OUTPUT_ROOT="${OUTPUT_ROOT:-/workspace/output}"

doctor() {
  echo "arch=$(uname -m)"
  /opt/venv/bin/python --version
  sumo --version | head -n1
  /opt/venv/bin/python - <<'PY'
import gymnasium, numpy, pyarrow, ray, torch, traci, sumolib
print(f"torch={torch.__version__} cuda={torch.cuda.is_available()}")
print(f"ray={ray.__version__} pyarrow={pyarrow.__version__} numpy={numpy.__version__}")
print(f"gymnasium={gymnasium.__version__}")
print("traci=ok sumolib=ok")
PY
  test -f "$CHECKPOINT_PATH/algorithm_state.pkl" && echo "checkpoint=$CHECKPOINT_PATH" || return 1
}

run_demo() {
  mkdir -p "$OUTPUT_ROOT"
  exec /opt/venv/bin/python /app/edge_deploy/demo_runtime.py \
    --checkpoint "$CHECKPOINT_PATH" --output-dir "$OUTPUT_ROOT/demo_$(date +%Y%m%d_%H%M%S)" "$@"
}

# 无头渲染视频：固定 checkpoint，输出到 OUTPUT_ROOT/demo_<时间戳>；
# 调用者可在末尾追加受控的 --episodes/--seed/--output-dir/--profile 覆盖默认值。
# --profile 仅用于选择评估场景 route 文件（见 render_demo.py 白名单），默认 baseline，
# 只影响推理评估流量/车辆组成，绝不训练或改 checkpoint。
run_render() {
  mkdir -p "$OUTPUT_ROOT"
  exec /opt/venv/bin/python /app/edge_deploy/render_demo.py \
    --checkpoint "$CHECKPOINT_PATH" --output-dir "$OUTPUT_ROOT/demo_$(date +%Y%m%d_%H%M%S)" \
    --profile "${PROFILE:-baseline}" "$@"
}

case "${1:-demo}" in
  doctor) doctor ;;
  demo) shift; run_demo --episodes 1 --seed 1000 "$@" ;;
  run) shift; run_demo "$@" ;;
  render) shift; run_render --episodes 1 --seed 1000 "$@" ;;
  help|-h|--help) echo "Usage: docker run IMAGE <doctor|demo|run|render> [--episodes N --seed N --profile <baseline|demand_0.2..1.4|cav_0.0..1.0>]" ;;
  *) echo "Unknown command: $1" >&2; exit 2 ;;
esac
