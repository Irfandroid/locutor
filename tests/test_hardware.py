from app import hardware

BASE = {"cpu": "test", "cores": 4, "ram_gb": 7.9, "disk_free_gb": 8.0,
        "cpu_compute_types": ["int8"], "gpu": None, "cuda_compute_types": []}


def profile(**over):
    return {**BASE, **over}


def test_weak_machine_gets_small():
    preset = hardware.choose_preset(profile(cores=2, ram_gb=4))
    assert preset["model"] == "small"
    assert preset["device"] == "cpu"
    assert preset["threads"] == 1


def test_8gb_laptop_gets_medium():
    preset = hardware.choose_preset(profile(cores=4, ram_gb=7.9))
    assert preset["preset"] == "cpu-medium"
    assert preset["model"] == "medium"
    assert preset["threads"] == 3


def test_gpu_with_cuda_gets_turbo():
    gpu = {"name": "RTX 4070", "vram_gb": 12.0, "driver": "555"}
    preset = hardware.choose_preset(profile(gpu=gpu, cuda_compute_types=["float16"],
                                            cores=12, ram_gb=32))
    assert preset["preset"] == "gpu-turbo"
    assert preset["model"] == "large-v3-turbo"
    assert preset["compute_type"] == "float16"


def test_gpu_without_cuda_stays_cpu():
    gpu = {"name": "Intel HD 620", "vram_gb": 1.0, "driver": "31"}
    preset = hardware.choose_preset(profile(gpu=gpu, cores=8, ram_gb=16))
    assert preset["device"] == "cpu"
    assert preset["model"] == "large-v3-turbo"


def test_small_gpu_uses_int8_float16():
    gpu = {"name": "GTX 1650", "vram_gb": 4.0, "driver": "555"}
    preset = hardware.choose_preset(profile(gpu=gpu, cuda_compute_types=["float16"]))
    assert preset["preset"] == "gpu-turbo"
    assert preset["compute_type"] == "int8_float16"


def test_disk_gate():
    assert hardware.disk_ok(profile(disk_free_gb=8.0), "small")
    assert not hardware.disk_ok(profile(disk_free_gb=1.0), "medium")
