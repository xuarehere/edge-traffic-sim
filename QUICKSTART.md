# EdgeTrafficSim Quickstart (v1.0.0)

**English** | [简体中文](./QUICKSTART.zh-CN.md)

## 1. Install Dependencies

```bash
pip install fastapi uvicorn pydantic httpx
```

## 2. Launch App 1 — Web Control Portal (`--demo`)

```bash
python edgetrafficsim.py web --demo --port 8000
```

Or use the one-click launchers:
- **Windows**: `demo.bat`
- **Linux / macOS**: `./demo.sh`

Visit `http://127.0.0.1:8000/login` and click **⚡ One-Click Sandbox Demo Sign-In**.

## 3. Launch App 2 — Headless A/B Benchmark CLI

```bash
python edgetrafficsim.py ab --profiles baseline,demand_1.2,cav_0.4 --incident nt2 --seed 1000
```

## 4. Run Full Verification Suite

```bash
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```
