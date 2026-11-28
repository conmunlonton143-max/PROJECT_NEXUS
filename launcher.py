"""
PROJECT NEXUS — Unified Launcher
Supports GUI mode (default), CLI diagnostics, Antigravity Bridge server, and first-run check.
"""
from __future__ import annotations
import sys
import os
import argparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Enable CUDA DLLs bundled with PyTorch for llama-cpp-python GPU offload
try:
    import torch
    _torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
    if os.path.isdir(_torch_lib) and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(_torch_lib)
except Exception:
    pass


def main():
    parser = argparse.ArgumentParser(description="PROJECT NEXUS — Self-Evolving AI System")
    parser.add_argument("--cli", action="store_true", help="Chạy giao diện Terminal tiếng Việt")
    parser.add_argument("--bridge", action="store_true", help="Run Antigravity HTTP bridge server")
    parser.add_argument("--port", type=int, default=8765, help="Bridge server port")
    parser.add_argument("--check", action="store_true", help="Run hardware & environment self-check")
    args = parser.parse_args()

    if args.cli:
        from nexus_cli import main as cli_main
        cli_main()
        return

    if args.check:
        from core.hardware_detector import HardwareDetector
        det = HardwareDetector()
        rep = det.detect_all()
        print(f"CPU: {rep.cpu.name} ({rep.cpu.physical_cores}P/{rep.cpu.logical_cores}L)")
        print(f"GPU: {rep.gpu.name} | VRAM: {rep.gpu.total_vram_gb}GB | CUDA: {rep.gpu.cuda_available}")
        print(f"RAM: {rep.ram.total_gb}GB | Free: {rep.ram.available_gb}GB")
        print(f"Recommended Drive: {rep.recommended_drive}")
        return

    if args.bridge:
        from core.antigravity_bridge import start_bridge_server
        start_bridge_server(port=args.port, background=False)
        return

    # Start bridge in background alongside GUI so Antigravity can connect anytime
    from core.nexus_context import get_nexus_context
    from core.antigravity_bridge import start_bridge_server
    ctx = get_nexus_context()
    try:
        start_bridge_server(port=ctx.settings.get("antigravity_bridge_port", 8765), background=True)
    except OSError:
        pass

    from app.main import launch
    launch()


if __name__ == "__main__":
    main()
