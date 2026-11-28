# PROJECT NEXUS — Autonomous Self-Evolving AI System

Local AI Research Laboratory built for Windows with NVIDIA CUDA support, PySide6 dark UI, multi-tier memory, self-diagnosis, sandboxed self-coding, LoRA & direct tensor weight lab, independent benchmarking, and an Antigravity collaboration HTTP bridge.

## Architecture
- `app/` — PySide6 dark laboratory desktop UI (9 pages)
- `core/` — Hardware detector, resource monitor, inference engine, model manager, token optimizer, context manager, self-diagnosis, self-coding, Antigravity HTTP bridge
- `evolution/` — Evolution loop (`OBSERVE → DIAGNOSE → PROPOSE → EXPERIMENT → EVALUATE → ACCEPT/REJECT`), LoRA manager, safetensors weight editor, checkpoint tracker
- `benchmark/` — Independent 8-category held-out evaluation suite & report generator
- `memory/` — SQLite multi-tier memory, knowledge DB, error DB, vector store
- `sandbox/` — Subprocess execution manager with permission guard & patch rollback

## Quick Start
```powershell
cd D:\PROJECT_NEXUS
python launcher.py           # Launch GUI + Antigravity Bridge (port 8765)
python launcher.py --check   # Hardware & CUDA self-check
python launcher.py --bridge  # Headless Antigravity Bridge API server
pytest tests/ -v             # Run automated test suite
```

## Antigravity Collaboration Bridge
When running, PROJECT NEXUS exposes a local HTTP API on `http://127.0.0.1:8765`:
- `GET /health` — Live GPU/RAM/CPU & model status
- `GET /v1/models` — Installed local models
- `POST /v1/chat/completions` — OpenAI-compatible local inference
- `POST /nexus/diagnose` — Self-diagnosis endpoint
- `POST /nexus/sandbox` — Sandboxed Python execution
