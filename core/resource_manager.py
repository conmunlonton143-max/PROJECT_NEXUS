"""
PROJECT NEXUS — Resource Manager
Real-time GPU/CPU/RAM monitoring with VRAM tracking.
"""
from __future__ import annotations
import time
import threading
from dataclasses import dataclass
from typing import Callable, Optional
import psutil


@dataclass
class ResourceSnapshot:
    timestamp: float = 0.0
    cpu_percent: float = 0.0
    ram_total_gb: float = 0.0
    ram_used_gb: float = 0.0
    ram_available_gb: float = 0.0
    ram_percent: float = 0.0
    vram_total_gb: float = 0.0
    vram_used_gb: float = 0.0
    vram_free_gb: float = 0.0
    vram_percent: float = 0.0
    gpu_util_percent: float = 0.0
    gpu_name: str = ""


class ResourceManager:
    """
    Polls CPU, RAM and GPU metrics at a configurable interval.
    Delivers snapshots to registered callbacks.
    Thread-safe.
    """

    def __init__(self, poll_interval_sec: float = 2.0):
        self._interval = poll_interval_sec
        self._callbacks: list[Callable[[ResourceSnapshot], None]] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_snapshot: Optional[ResourceSnapshot] = None
        self._lock = threading.Lock()
        self._cuda_available = False
        self._init_cuda()

    def _init_cuda(self):
        try:
            import torch
            self._cuda_available = torch.cuda.is_available()
        except ImportError:
            self._cuda_available = False

    def register_callback(self, cb: Callable[[ResourceSnapshot], None]):
        with self._lock:
            self._callbacks.append(cb)

    def unregister_callback(self, cb: Callable[[ResourceSnapshot], None]):
        with self._lock:
            try:
                self._callbacks.remove(cb)
            except ValueError:
                pass

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True, name="ResourceMonitor")
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)

    def snapshot(self) -> ResourceSnapshot:
        """Return a fresh synchronous snapshot."""
        return self._collect()

    @property
    def last_snapshot(self) -> Optional[ResourceSnapshot]:
        with self._lock:
            return self._last_snapshot

    def _poll_loop(self):
        while self._running:
            snap = self._collect()
            with self._lock:
                self._last_snapshot = snap
                callbacks = list(self._callbacks)
            for cb in callbacks:
                try:
                    cb(snap)
                except Exception:
                    pass
            time.sleep(self._interval)

    def _collect(self) -> ResourceSnapshot:
        snap = ResourceSnapshot(timestamp=time.time())

        # CPU
        snap.cpu_percent = psutil.cpu_percent(interval=None)

        # RAM
        vm = psutil.virtual_memory()
        snap.ram_total_gb = vm.total / 1024**3
        snap.ram_used_gb = vm.used / 1024**3
        snap.ram_available_gb = vm.available / 1024**3
        snap.ram_percent = vm.percent

        # GPU (via PyTorch)
        if self._cuda_available:
            try:
                import torch
                props = torch.cuda.get_device_properties(0)
                snap.gpu_name = torch.cuda.get_device_name(0)
                snap.vram_total_gb = props.total_memory / 1024**3
                reserved = torch.cuda.memory_reserved(0)
                snap.vram_used_gb = reserved / 1024**3
                snap.vram_free_gb = (props.total_memory - reserved) / 1024**3
                snap.vram_percent = (reserved / props.total_memory) * 100
            except Exception:
                pass

        # GPU util via nvidia-smi (non-blocking best-effort)
        try:
            import subprocess
            r = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=1
            )
            if r.returncode == 0:
                snap.gpu_util_percent = float(r.stdout.strip())
        except Exception:
            pass

        return snap

    def get_vram_budget_gb(self) -> float:
        """How much VRAM is currently free minus 0.5 GB safety margin."""
        snap = self._last_snapshot or self._collect()
        return max(0.0, snap.vram_free_gb - 0.5)


# Module-level singleton
_manager: Optional[ResourceManager] = None


def get_resource_manager() -> ResourceManager:
    global _manager
    if _manager is None:
        _manager = ResourceManager(poll_interval_sec=2.0)
    return _manager
