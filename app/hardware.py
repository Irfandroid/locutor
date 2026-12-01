import ctypes
import os
import platform
import shutil
import subprocess

from . import config


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def ram_gb() -> float:
    stat = _MemoryStatusEx()
    stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
        return round(stat.ullTotalPhys / 1024**3, 1)
    return 0.0


def _cpu_name() -> str:
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
        ) as key:
            return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
    except OSError:
        return platform.processor() or "unknown CPU"


def _nvidia() -> dict | None:
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15, check=True,
        ).stdout.strip().splitlines()[0]
        name, vram_mb, driver = (p.strip() for p in out.split(","))
        return {"name": name, "vram_gb": round(float(vram_mb) / 1024, 1), "driver": driver}
    except (subprocess.SubprocessError, ValueError, IndexError):
        return None


def cuda_compute_types() -> list[str]:
    try:
        import ctranslate2

        return ctranslate2.get_supported_compute_types("cuda")
    except Exception:
        return []


def cpu_compute_types() -> list[str]:
    try:
        import ctranslate2

        return sorted(ctranslate2.get_supported_compute_types("cpu"))
    except Exception:
        return ["int8"]


def probe() -> dict:
    config.ensure_dirs()
    nvidia = _nvidia()
    return {
        "cpu": _cpu_name(),
        "cores": os.cpu_count() or 1,
        "ram_gb": ram_gb(),
        "disk_free_gb": round(shutil.disk_usage(config.MODEL_DIR).free / 1024**3, 1),
        "cpu_compute_types": cpu_compute_types(),
        "gpu": nvidia,
        "cuda_compute_types": cuda_compute_types() if nvidia else [],
    }


def describe(profile: dict) -> str:
    gpu = profile.get("gpu")
    gpu_text = "tanpa GPU terpakai"
    if gpu:
        gpu_text = f"{gpu['name']} ({gpu['vram_gb']} GB VRAM, driver {gpu['driver']})"
        if not profile.get("cuda_compute_types"):
            gpu_text += " — CUDA tidak siap, pakai CPU"
    return (
        f"{profile['cpu']} · {profile['cores']} thread · {profile['ram_gb']} GB RAM · "
        f"{gpu_text} · disk bebas {profile['disk_free_gb']} GB"
    )


REQUIRED_BYTES = {
    "small": 500,
    "medium": 1500,
    "large-v3-turbo": 1700,
}


def choose_preset(profile: dict) -> dict:
    """Hardware -> model/device knobs. Keep in sync with PRD policy table.

    Multilingual models only: distil-large-v3 is English-only and would hurt
    ID/EN recordings. GPU path is used only when CTranslate2 reports CUDA.
    """
    cores = profile["cores"]
    ram = profile["ram_gb"]
    threads = max(1, cores - 1)
    gpu = profile.get("gpu")
    cuda = bool(profile.get("cuda_compute_types"))

    if gpu and cuda:
        compute = "float16" if gpu["vram_gb"] >= 5.5 else "int8_float16"
        batch = 8 if gpu["vram_gb"] >= 5.5 else 4
        return {"preset": "gpu-turbo", "tier": "Kuat (GPU)", "model": "large-v3-turbo",
                "device": "cuda", "compute_type": compute, "beam": 5,
                "batch": batch, "threads": threads}
    if cores >= 8 and ram >= 16:
        return {"preset": "cpu-turbo", "tier": "Kuat (CPU)", "model": "large-v3-turbo",
                "device": "cpu", "compute_type": "int8", "beam": 1,
                "batch": 0, "threads": threads}
    if cores >= 4 and ram >= 7.5:
        return {"preset": "cpu-medium", "tier": "Seimbang", "model": "medium",
                "device": "cpu", "compute_type": "int8", "beam": 1,
                "batch": 0, "threads": threads}
    return {"preset": "cpu-small", "tier": "Minimal", "model": "small",
            "device": "cpu", "compute_type": "int8", "beam": 1,
            "batch": 0, "threads": threads}


def disk_ok(profile: dict, model: str) -> bool:
    return profile["disk_free_gb"] >= REQUIRED_BYTES.get(model, 2000) / 1024 + 1.5
