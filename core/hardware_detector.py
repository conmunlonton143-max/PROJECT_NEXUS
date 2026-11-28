"""
PROJECT NEXUS — Hardware Detector
Performs live hardware inspection and returns structured data.
"""
from __future__ import annotations
import platform
import os
import sys
import json
import subprocess
from dataclasses import dataclass, field, asdict
from typing import Optional
import psutil


@dataclass
class CPUInfo:
    name: str = "Unknown"
    architecture: str = "Unknown"
    physical_cores: int = 0
    logical_cores: int = 0
    max_freq_mhz: float = 0.0
    current_freq_mhz: float = 0.0
    l2_cache_kb: int = 0
    l3_cache_kb: int = 0


@dataclass
class GPUInfo:
    name: str = "Unknown"
    total_vram_gb: float = 0.0
    free_vram_gb: float = 0.0
    driver_version: str = "Unknown"
    cuda_version: str = "N/A"
    compute_capability: str = "N/A"
    cuda_available: bool = False
    multiprocessors: int = 0
    power_limit_w: float = 0.0
    power_draw_w: float = 0.0


@dataclass
class RAMInfo:
    total_gb: float = 0.0
    available_gb: float = 0.0
    used_gb: float = 0.0
    percent_used: float = 0.0


@dataclass
class DriveInfo:
    letter: str = ""
    total_gb: float = 0.0
    free_gb: float = 0.0
    filesystem: str = ""
    recommended: bool = False


@dataclass
class SoftwareInfo:
    os_name: str = ""
    os_version: str = ""
    python_version: str = ""
    python_path: str = ""
    git_available: bool = False
    cuda_toolkit_available: bool = False
    torch_version: str = ""
    torch_cuda: bool = False
    transformers_version: str = ""
    peft_version: str = ""
    pyside6_version: str = ""


@dataclass
class HardwareReport:
    cpu: CPUInfo = field(default_factory=CPUInfo)
    gpu: GPUInfo = field(default_factory=GPUInfo)
    ram: RAMInfo = field(default_factory=RAMInfo)
    drives: list[DriveInfo] = field(default_factory=list)
    software: SoftwareInfo = field(default_factory=SoftwareInfo)
    recommended_drive: str = "D:"
    recommended_model_path: str = ""


class HardwareDetector:
    """Autonomous hardware detection engine for Project Nexus."""

    def __init__(self):
        self.report = HardwareReport()

    def detect_all(self) -> HardwareReport:
        """Run full hardware detection and return report."""
        self._detect_cpu()
        self._detect_gpu()
        self._detect_ram()
        self._detect_storage()
        self._detect_software()
        self._select_recommended_drive()
        return self.report

    def _detect_cpu(self):
        cpu = self.report.cpu
        cpu.physical_cores = psutil.cpu_count(logical=False) or 0
        cpu.logical_cores = psutil.cpu_count(logical=True) or 0
        try:
            freq = psutil.cpu_freq()
            if freq:
                cpu.max_freq_mhz = freq.max
                cpu.current_freq_mhz = freq.current
        except Exception:
            pass

        # Get CPU name via platform/registry on Windows
        cpu.architecture = platform.machine()
        try:
            if sys.platform == "win32":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                     r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                cpu.name = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
                winreg.CloseKey(key)
        except Exception:
            cpu.name = platform.processor()

    def _detect_gpu(self):
        gpu = self.report.gpu

        # Try torch CUDA first
        try:
            import torch
            if torch.cuda.is_available():
                gpu.cuda_available = True
                gpu.name = torch.cuda.get_device_name(0)
                props = torch.cuda.get_device_properties(0)
                gpu.total_vram_gb = round(props.total_memory / 1024**3, 2)
                gpu.free_vram_gb = round(
                    (props.total_memory - torch.cuda.memory_reserved(0)) / 1024**3, 2
                )
                gpu.compute_capability = f"{props.major}.{props.minor}"
                gpu.multiprocessors = props.multi_processor_count
                gpu.cuda_version = torch.version.cuda or "N/A"
        except Exception:
            pass

        # Try nvidia-smi for driver/power
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=driver_version,power.limit,power.draw",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split(",")
                if len(parts) >= 1:
                    gpu.driver_version = parts[0].strip()
                if len(parts) >= 2:
                    try:
                        gpu.power_limit_w = float(parts[1].strip())
                    except ValueError:
                        pass
                if len(parts) >= 3:
                    try:
                        gpu.power_draw_w = float(parts[2].strip())
                    except ValueError:
                        pass
        except Exception:
            pass

    def _detect_ram(self):
        vm = psutil.virtual_memory()
        ram = self.report.ram
        ram.total_gb = round(vm.total / 1024**3, 2)
        ram.available_gb = round(vm.available / 1024**3, 2)
        ram.used_gb = round(vm.used / 1024**3, 2)
        ram.percent_used = vm.percent

    def _detect_storage(self):
        drives = []
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                drive = DriveInfo(
                    letter=part.device.replace(":\\", ":").replace("/", ""),
                    total_gb=round(usage.total / 1024**3, 2),
                    free_gb=round(usage.free / 1024**3, 2),
                    filesystem=part.fstype,
                )
                drives.append(drive)
            except PermissionError:
                continue
        self.report.drives = drives

    def _select_recommended_drive(self):
        """Select drive with most free space (excluding system if another is bigger)."""
        best = None
        for drive in self.report.drives:
            if drive.free_gb > 20:  # At least 20 GB free
                if best is None or drive.free_gb > best.free_gb:
                    best = drive
        if best:
            best.recommended = True
            self.report.recommended_drive = best.letter
            self.report.recommended_model_path = os.path.join(
                best.letter + "\\", "PROJECT_NEXUS", "models"
            )

    def _detect_software(self):
        sw = self.report.software
        sw.os_name = platform.system()
        sw.os_version = platform.version()
        sw.python_version = platform.python_version()
        sw.python_path = sys.executable

        # Git
        try:
            r = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=5)
            sw.git_available = r.returncode == 0
        except Exception:
            sw.git_available = False

        # CUDA toolkit
        try:
            r = subprocess.run(["nvcc", "--version"], capture_output=True, text=True, timeout=5)
            sw.cuda_toolkit_available = r.returncode == 0
        except Exception:
            sw.cuda_toolkit_available = False

        # Package versions
        def _pkg_version(name: str) -> str:
            try:
                import importlib.metadata
                return importlib.metadata.version(name)
            except Exception:
                return ""

        sw.torch_version = _pkg_version("torch")
        sw.transformers_version = _pkg_version("transformers")
        sw.peft_version = _pkg_version("peft")
        sw.pyside6_version = _pkg_version("PySide6")

        try:
            import torch
            sw.torch_cuda = torch.cuda.is_available()
        except Exception:
            sw.torch_cuda = False

    def get_vram_budget_gb(self) -> float:
        """Return safe VRAM budget for model loading."""
        return max(0.0, self.report.gpu.total_vram_gb - 1.5)

    def get_ram_budget_gb(self) -> float:
        """Return safe RAM budget."""
        return max(0.0, self.report.ram.total_gb - 4.0)

    def to_dict(self) -> dict:
        return asdict(self.report)

    def save_report(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)


# Singleton for use across the application
_detector: Optional[HardwareDetector] = None
_report: Optional[HardwareReport] = None


def get_hardware_report() -> HardwareReport:
    global _detector, _report
    if _report is None:
        _detector = HardwareDetector()
        _report = _detector.detect_all()
    return _report


def get_vram_budget() -> float:
    return get_hardware_report().gpu.total_vram_gb - 1.5


if __name__ == "__main__":
    det = HardwareDetector()
    report = det.detect_all()
    print(f"CPU: {report.cpu.name} ({report.cpu.physical_cores}P/{report.cpu.logical_cores}L)")
    print(f"GPU: {report.gpu.name} | VRAM: {report.gpu.total_vram_gb:.2f} GB | CUDA: {report.gpu.cuda_available}")
    print(f"RAM: {report.ram.total_gb:.1f} GB total, {report.ram.available_gb:.1f} GB free")
    print(f"Drives: {[(d.letter, d.free_gb) for d in report.drives]}")
    print(f"Recommended drive: {report.recommended_drive}")
    print(f"VRAM budget for model: {det.get_vram_budget_gb():.2f} GB")
