# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Webnerd.pt / Joaquim Venâncio
"""Optional, read-only hardware providers. No driver installation or elevation."""
import csv
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

import psutil


def empty_sensors(reason='unavailable'):
    return dict(gpuName='', gpuLoad=None, gpuMemory='', gpuTemp=None,
                cpuTemp=None, cpuSensor='', diskTemp=None, gpuSource='', reason=reason)


def number(value, low=0, high=float('inf')):
    try:
        result = float(value)
        return result if math.isfinite(result) and low <= result <= high else None
    except (TypeError, ValueError):
        return None


def run_readonly(arguments, timeout):
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    result = subprocess.run(arguments, shell=False, capture_output=True,
                            encoding='utf-8-sig', errors='replace', timeout=timeout,
                            creationflags=flags, check=False)
    if result.returncode:
        raise OSError('Sensor provider unavailable')
    return result.stdout.strip()


def parse_nvidia(text):
    rows = list(csv.reader(io.StringIO(text), skipinitialspace=True))
    if not rows or len(rows[0]) != 5:
        return {}
    name, load, used, total, temperature = (value.strip() for value in rows[0])
    used, total = number(used), number(total)
    memory = f'{used:.0f} / {total:.0f} MiB VRAM' if used is not None and total is not None else ''
    return dict(gpuName=name, gpuLoad=number(load, high=100), gpuMemory=memory,
                gpuTemp=number(temperature, high=150), gpuSource='NVIDIA · GPU 0')


def read_nvidia():
    candidates = [shutil.which('nvidia-smi')]
    if os.name == 'nt':
        candidates += [str(Path(os.environ.get('SystemRoot', 'C:\\Windows')) / 'System32' / 'nvidia-smi.exe'),
                       str(Path(os.environ.get('ProgramFiles', 'C:\\Program Files')) / 'NVIDIA Corporation' / 'NVSMI' / 'nvidia-smi.exe')]
    executable = next((path for path in candidates if path and Path(path).is_file()), None)
    if not executable:
        return {}
    return parse_nvidia(run_readonly([executable,
        '--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu',
        '--format=csv,noheader,nounits'], timeout=2))


def lhm_running():
    for process in psutil.process_iter(['name']):
        try:
            if (process.info['name'] or '').casefold() == 'librehardwaremonitor.exe':
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return False


def rows(value):
    if isinstance(value, dict):
        return [value]
    return value if isinstance(value, list) else []


def parse_lhm(data):
    hardware = {str(item.get('Identifier', '')): str(item.get('Name', ''))
                for item in rows(data.get('hardware')) if isinstance(item, dict)}
    sensors = [item for item in rows(data.get('sensors')) if isinstance(item, dict)]
    result = {}
    cpu = []
    storage = []
    gpu_groups = {}
    for sensor in sensors:
        identifier = str(sensor.get('Identifier', '')).casefold()
        parent = str(sensor.get('Parent', ''))
        name = str(sensor.get('Name', ''))
        kind = str(sensor.get('SensorType', '')).casefold()
        value = number(sensor.get('Value'))
        if value is None:
            continue
        if kind == 'temperature' and value <= 150:
            if identifier.startswith(('/intelcpu/', '/amdcpu/')):
                preferred = any(token in name.casefold() for token in ('package', 'tctl', 'tdie'))
                cpu.append((preferred, value, name))
            elif identifier.startswith(('/hdd/', '/ssd/', '/nvme/')):
                storage.append(value)
        if parent.casefold().startswith(('/gpu-nvidia/', '/gpu-amd/', '/gpu-intel/')):
            group = gpu_groups.setdefault(parent, dict(gpuName=hardware.get(parent, parent),
                                                       gpuLoad=None, gpuTemp=None,
                                                       gpuMemory='', gpuSource='LibreHardwareMonitor'))
            if kind == 'load' and name.casefold() in ('gpu core', 'gpu total', 'd3d 3d') and value <= 100:
                group['gpuLoad'] = value
            if kind == 'temperature' and value <= 150:
                # Prefer the core temperature over hotspot/memory readings.
                priority = 1 if name.casefold() in ('gpu core', 'gpu temperature') else 0
                if group.get('_priority', -1) < priority:
                    group['gpuTemp'], group['_priority'] = value, priority
    if cpu:
        preferred = [item for item in cpu if item[0]] or cpu
        _, value, name = max(preferred, key=lambda item: item[1])
        result.update(cpuTemp=value, cpuSensor='LibreHardwareMonitor · ' + name)
    if storage:
        result['diskTemp'] = storage[0]
    if gpu_groups:
        # First GPU provider; never merge utilization from multiple adapters.
        group = gpu_groups[sorted(gpu_groups)[0]].copy()
        group.pop('_priority', None)
        result.update(group)
    return result


LHM_QUERY = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
try {
    $sensors = @(Get-CimInstance -Namespace 'root\LibreHardwareMonitor' -ClassName Sensor -ErrorAction Stop |
        Where-Object { $_.SensorType -in @('Temperature', 'Load') } |
        Select-Object Identifier, Parent, Name, SensorType, Value)
    $hardware = @(Get-CimInstance -Namespace 'root\LibreHardwareMonitor' -ClassName Hardware -ErrorAction Stop |
        Select-Object Identifier, Name)
    @{sensors=$sensors; hardware=$hardware} | ConvertTo-Json -Compress -Depth 5
} catch { exit 3 }
'''


def read_lhm():
    windows = Path(os.environ.get('SystemRoot', 'C:\\Windows'))
    powershell = windows / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
    if not powershell.is_file():
        raise OSError('PowerShell unavailable')
    text = run_readonly([str(powershell), '-NoProfile', '-NonInteractive', '-Command', LHM_QUERY], timeout=4)
    data = json.loads(text)
    return parse_lhm(data) if isinstance(data, dict) else {}


def read_sensors(use_lhm=True):
    result = empty_sensors()
    if os.name != 'nt':
        return empty_sensors('not_windows')
    nvidia = {}
    try:
        nvidia = read_nvidia()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    if use_lhm:
        if lhm_running():
            try:
                lhm = read_lhm()
                result.update(lhm)
                if not lhm:
                    result['reason'] = 'lhm_unavailable'
            except (OSError, ValueError, subprocess.SubprocessError):
                result['reason'] = 'lhm_unavailable'
        else:
            result['reason'] = 'lhm_not_running'
    # Keep each NVIDIA GPU metric together, including missing values, so temperatures
    # from a different LHM GPU cannot accidentally be attributed to NVIDIA GPU 0.
    if nvidia:
        result.update(nvidia)
    return result
