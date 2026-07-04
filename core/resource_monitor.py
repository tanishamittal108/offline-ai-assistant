"""
core/resource_monitor.py
=========================
Lightweight background sampler for system resource usage during a
single inference call. Used by every benchmark script so that RAM,
CPU, and GPU numbers are measured DURING generation, not before/after.

Design notes:
  - Runs in a daemon thread that samples every `interval` seconds.
  - Tracks peak RAM (resident set size of the Ollama server process,
    falling back to system-wide RAM if the process can't be found --
    e.g. if Ollama is running as a separate service/container).
  - Tracks average CPU% across the sampling window.
  - Tracks GPU memory + utilization via NVIDIA's pynvml if available.
    On machines without an NVIDIA GPU (or without pynvml installed),
    GPU fields simply stay None -- the rest of the pipeline tolerates
    this gracefully, it does not crash.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import psutil

try:
    import pynvml
    _NVML_AVAILABLE = True
except ImportError:
    _NVML_AVAILABLE = False


def find_ollama_process() -> Optional[psutil.Process]:
    """
    Best-effort lookup of the running `ollama` server process, so we can
    report its specific RAM/CPU usage rather than whole-system numbers.
    Returns None if it can't be found (monitor falls back to system-wide).
    """
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if "ollama" in name:
                return proc
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return None


@dataclass
class ResourceSample:
    peak_ram_mb: float = 0.0
    avg_cpu_percent: float = 0.0
    peak_gpu_mem_mb: Optional[float] = None
    avg_gpu_util_percent: Optional[float] = None
    sample_count: int = 0
    _cpu_readings: list = field(default_factory=list, repr=False)
    _gpu_util_readings: list = field(default_factory=list, repr=False)


class ResourceMonitor:
    """
    Usage:
        monitor = ResourceMonitor()
        monitor.start()
        ... run inference ...
        result = monitor.stop()   # -> ResourceSample
    """

    def __init__(self, interval: float = 0.2):
        self.interval = interval
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._sample = ResourceSample()
        self._gpu_handle = None

        if _NVML_AVAILABLE:
            try:
                pynvml.nvmlInit()
                self._gpu_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                self._gpu_handle = None

    def _poll_loop(self):
        proc = find_ollama_process()
        # Prime cpu_percent() once; the first call after process discovery
        # always returns 0.0 by design of psutil's interval-less mode.
        if proc:
            try:
                proc.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                proc = None

        while not self._stop_event.is_set():
            # --- RAM + CPU ---
            try:
                if proc and proc.is_running():
                    mem_mb = proc.memory_info().rss / (1024 * 1024)
                    cpu_pct = proc.cpu_percent(interval=None)
                else:
                    vm = psutil.virtual_memory()
                    mem_mb = (vm.total - vm.available) / (1024 * 1024)
                    cpu_pct = psutil.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                vm = psutil.virtual_memory()
                mem_mb = (vm.total - vm.available) / (1024 * 1024)
                cpu_pct = psutil.cpu_percent(interval=None)

            self._sample.peak_ram_mb = max(self._sample.peak_ram_mb, mem_mb)
            self._sample._cpu_readings.append(cpu_pct)

            # --- GPU (NVIDIA only) ---
            if self._gpu_handle is not None:
                try:
                    mem_info = pynvml.nvmlDeviceGetMemoryInfo(self._gpu_handle)
                    util_info = pynvml.nvmlDeviceGetUtilizationRates(self._gpu_handle)
                    gpu_mem_mb = mem_info.used / (1024 * 1024)
                    if self._sample.peak_gpu_mem_mb is None:
                        self._sample.peak_gpu_mem_mb = gpu_mem_mb
                    else:
                        self._sample.peak_gpu_mem_mb = max(self._sample.peak_gpu_mem_mb, gpu_mem_mb)
                    self._sample._gpu_util_readings.append(util_info.gpu)
                except Exception:
                    pass

            self._sample.sample_count += 1
            self._stop_event.wait(self.interval)

    def start(self):
        self._stop_event.clear()
        self._sample = ResourceSample()
        # Re-acquire GPU handle defensively in case of long-lived monitors
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self) -> ResourceSample:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

        readings = self._sample._cpu_readings
        self._sample.avg_cpu_percent = sum(readings) / len(readings) if readings else 0.0

        gpu_readings = self._sample._gpu_util_readings
        if gpu_readings:
            self._sample.avg_gpu_util_percent = sum(gpu_readings) / len(gpu_readings)

        return self._sample

    def __del__(self):
        if _NVML_AVAILABLE and self._gpu_handle is not None:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
