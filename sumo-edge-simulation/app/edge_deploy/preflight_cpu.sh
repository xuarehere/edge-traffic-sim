#!/usr/bin/env bash
# CPU-only 边缘节点部署预检脚本（在节点上运行）。
# 逐项检查：架构 / Python / PyTorch / Ray-RLlib / traci / sumolib / SUMO_HOME /
# sumo 可执行 / checkpoint 存在 / CPU 可用。
# 任何一项 [FAIL] 都视为致命，退出码非 0（注意：本脚本只检查，不安装任何依赖）。
set -u

# ---- Python 解释器选择：优先 PYTHON_BIN 环境变量，其次当前虚拟环境（VIRTUAL_ENV），最后系统 python3 ----
PYTHON_BIN="${PYTHON_BIN:-${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
DEFAULT_CKPT="$PROJECT_DIR/results/runs/joint_sync_v1_seed0_20260722-105557/step600"

PASS=0; FAIL=0; WARN=0
pass() { PASS=$((PASS+1)); echo "  [PASS] $1"; }
fail() { FAIL=$((FAIL+1)); echo "  [FAIL] $1"; }
warn() { WARN=$((WARN+1)); echo "  [WARN] $1"; }

echo "================ CPU-only 边缘部署预检 ================"
echo "脚本目录 : $SCRIPT_DIR"
echo "项目目录 : $PROJECT_DIR"
echo "Python解释器: $PYTHON_BIN"
"$PYTHON_BIN" --version
"$PYTHON_BIN" -c "import sys; print(sys.executable)"

# ---------- 1. 架构 ----------
echo "[1/10] 架构 (uname -m)"
ARCH="$(uname -m 2>/dev/null || echo unknown)"
echo "  -> $ARCH"
if [ "$ARCH" = "aarch64" ]; then
    pass "aarch64 (RK3588)"
else
    warn "非 aarch64（预期 aarch64，实际 $ARCH；仅提示，不阻断）"
fi

# ---------- 2. Python 版本 ----------
echo "[2/10] Python 版本"
PYV="$("$PYTHON_BIN" --version 2>&1 || echo '无可用 python')"
echo "  -> $PYV"
case "$PYV" in
    "Python 3.10"*)
        pass "Python 3.10（$PYV）" ;;
    "Python 3."*)
        warn "$PYV（预期 3.10.x，仅提示）" ;;
    *)
        fail "未找到可用的 Python 解释器（$PYV）" ;;
esac

# ---------- 3. PyTorch ----------
echo "[3/10] PyTorch 可导入"
TMP=/tmp/preflight_$$.txt
if "$PYTHON_BIN" -c "import torch; print(torch.__version__)" >"$TMP" 2>&1; then
    pass "torch $(cat "$TMP")"
else
    fail "torch 导入失败: $(tail -1 "$TMP")（不要自动安装，报告缺少的依赖与建议版本）"
fi

# ---------- 4. Ray / RLlib ----------
echo "[4/10] Ray / RLlib 可导入"
if "$PYTHON_BIN" -c "import ray, ray.rllib; print(ray.__version__)" >"$TMP" 2>&1; then
    pass "ray $(cat "$TMP")"
else
    fail "ray/rllib 导入失败: $(tail -1 "$TMP")（不要自动更换版本，报告缺少的 wheel 与建议版本）"
fi

# ---------- 5 / 6. traci / sumolib（依赖 SUMO_HOME/tools）----------
if [ -n "${SUMO_HOME:-}" ]; then
    export PYTHONPATH="$SUMO_HOME/tools${PYTHONPATH:+:$PYTHONPATH}"
fi
echo "[5/10] traci 可导入"
if "$PYTHON_BIN" -c "import traci; print(traci.__version__ if hasattr(traci,'__version__') else 'ok')" >"$TMP" 2>&1; then
    pass "traci 导入成功"
else
    fail "traci 导入失败: $(tail -1 "$TMP")（需要 SUMO 发行版的 tools 目录）"
fi
echo "[6/10] sumolib 可导入"
if "$PYTHON_BIN" -c "import sumolib; print('ok')" >"$TMP" 2>&1; then
    pass "sumolib 导入成功"
else
    fail "sumolib 导入失败: $(tail -1 "$TMP")"
fi

# ---------- 7. SUMO_HOME ----------
echo "[7/10] SUMO_HOME 已设置"
if [ -n "${SUMO_HOME:-}" ]; then
    if [ -d "$SUMO_HOME" ]; then
        pass "SUMO_HOME=$SUMO_HOME"
    else
        fail "SUMO_HOME=$SUMO_HOME 目录不存在"
    fi
else
    fail "SUMO_HOME 未设置（export SUMO_HOME=/path/to/sumo，见 README）"
fi

# ---------- 8. sumo 可执行 ----------
echo "[8/10] sumo 可执行"
SUMO_BIN=""
if [ -n "${SUMO_HOME:-}" ] && [ -x "${SUMO_HOME:-}/bin/sumo" ]; then
    SUMO_BIN="${SUMO_HOME:-}/bin/sumo"
elif command -v sumo >/dev/null 2>&1; then
    SUMO_BIN="$(command -v sumo)"
fi
if [ -n "$SUMO_BIN" ]; then
    SUMO_VER="$("$SUMO_BIN" --version 2>&1 | head -1)"
    pass "sumo 可执行: $SUMO_BIN"
    echo "     -> $SUMO_VER"
else
    fail "未找到 sumo 可执行文件（${SUMO_HOME:-未设置}/bin/sumo 或 PATH 中均无）"
fi

# ---------- 9. checkpoint 存在 ----------
echo "[9/10] checkpoint 存在（V1 step600）"
CKPT="${CHECKPOINT:-$DEFAULT_CKPT}"
if [ -f "$CKPT/algorithm_state.pkl" ] && [ -d "$CKPT/policies" ]; then
    N_POL="$(ls "$CKPT/policies" 2>/dev/null | wc -l)"
    pass "checkpoint 存在: $CKPT（$N_POL 个策略: platoon + 6 信号）"
else
    fail "checkpoint 不存在或缺少 algorithm_state.pkl: $CKPT"
fi

# ---------- 10. CPU 可用 ----------
echo "[10/10] CPU 可用"
if command -v nproc >/dev/null 2>&1; then
    NCORE="$(nproc)"
elif [ -r /proc/cpuinfo ]; then
    NCORE="$(grep -c ^processor /proc/cpuinfo 2>/dev/null || echo ?)"
else
    NCORE="$("$PYTHON_BIN" -c "import os; print(os.cpu_count() or '?')" 2>/dev/null || echo ?)"
fi
echo "  -> 逻辑核数: $NCORE"
MEM="$(awk '/MemTotal/{printf "%.1f GB", $2/1024/1024}' /proc/meminfo 2>/dev/null || echo '?')"
echo "  -> 内存: $MEM"
if [ "$NCORE" -ge 1 ] 2>/dev/null; then
    pass "CPU 可用（$NCORE 核，$MEM）"
else
    fail "无法确认 CPU"
fi

rm -f "$TMP"

echo "====================================================="
echo "预检结果: PASS=$PASS FAIL=$FAIL WARN=$WARN"
if [ "$FAIL" -eq 0 ]; then
    echo "=> 全部致命项通过，可以运行 smoke test："
    echo "   \"$PYTHON_BIN\" edge_deploy/demo_runtime.py --episodes 1 --seed 1000 --output-dir edge_deploy/logs/smoke_test"
    exit 0
else
    echo "=> 存在 $FAIL 个致命失败：请先修复（本脚本/部署要求均禁止自动安装依赖）。"
    exit 1
fi
