# EdgeTrafficSim 快速开始指南 (v1.0.0)

[English](./QUICKSTART.md) | **简体中文**

## 1. 安装运行依赖

```bash
pip install fastapi uvicorn pydantic httpx
```

## 2. 启动应用 1 — Web 管控平台（`--demo` 沙盒模式）

```bash
python edgetrafficsim.py web --demo --port 8000
```

也可直接双击或运行根目录一键脚本：
- **Windows**：`demo.bat`
- **Linux / macOS**：`./demo.sh`

访问 `http://127.0.0.1:8000/login` 并点击 **⚡ 一键沙盒演示登录** 即可免配置进入控制台。

## 3. 启动应用 2 — 无头 A/B 策略矩阵评测 CLI

```bash
python edgetrafficsim.py ab --profiles baseline,demand_1.2,cav_0.4 --incident nt2 --seed 1000
```

## 4. 运行全量自动化验证测试

```bash
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```
