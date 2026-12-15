"""Looks at the computer so the app can give simple, tailored advice."""
import os
import platform
import shutil
import subprocess
from dataclasses import dataclass


@dataclass
class SystemInfo:
    arch: str            # "amd64" or "arm64"
    ram_gb: float
    gpu: str             # "nvidia", "amd" or "none"
    gpu_name: str
    nvidia_driver_ok: bool

    @property
    def supported(self) -> bool:
        return self.arch in ("amd64", "arm64")

    def describe(self) -> str:
        gpu = {"nvidia": "NVIDIA graphics card", "amd": "AMD graphics card"}.get(self.gpu, "no dedicated graphics card")
        if self.gpu_name:
            gpu += f" ({self.gpu_name})"
        return f"{self.ram_gb:.0f} GB memory, {gpu}"

    def recommended_max_model_gb(self) -> float:
        """Rough upper bound for a model download that will run comfortably."""
        return max(1.0, self.ram_gb * 0.5)


def _arch() -> str:
    m = platform.machine().lower()
    if m in ("x86_64", "amd64"):
        return "amd64"
    if m in ("aarch64", "arm64"):
        return "arm64"
    return m


def _ram_gb() -> float:
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 1024 / 1024
    except OSError:
        pass
    return 0.0


def _gpu() -> tuple[str, str, bool]:
    # NVIDIA: driver exposes /proc/driver/nvidia when installed.
    if os.path.exists("/proc/driver/nvidia/version") or shutil.which("nvidia-smi"):
        name = ""
        if shutil.which("nvidia-smi"):
            try:
                name = subprocess.run(
                    ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                    capture_output=True, text=True, timeout=5,
                ).stdout.strip().splitlines()[0]
            except Exception:
                pass
        return "nvidia", name, True
    # Look at PCI vendors to spot cards without drivers.
    vendors = set()
    try:
        for dev in os.listdir("/sys/bus/pci/devices"):
            base = f"/sys/bus/pci/devices/{dev}"
            with open(f"{base}/class") as f:
                if not f.read().startswith("0x03"):  # display controller
                    continue
            with open(f"{base}/vendor") as f:
                vendors.add(f.read().strip())
    except OSError:
        pass
    if "0x1002" in vendors and os.path.exists("/dev/kfd"):
        return "amd", "", True
    if "0x10de" in vendors:
        return "nvidia", "", False   # card present, driver missing
    return "none", "", False


def detect() -> SystemInfo:
    gpu, name, ok = _gpu()
    return SystemInfo(arch=_arch(), ram_gb=_ram_gb(), gpu=gpu, gpu_name=name, nvidia_driver_ok=ok)
