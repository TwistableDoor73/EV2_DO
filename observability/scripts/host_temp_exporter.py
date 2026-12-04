#!/usr/bin/env python3
"""Collect host thermal sensor readings (or CPU-derived estimate on EC2) and export via OTLP/HTTP JSON."""

import glob
import json
import os
import socket
import time
import urllib.error
import urllib.request

OTLP_METRICS_URL = os.getenv("OTEL_EXPORTER_OTLP_METRICS_ENDPOINT", "http://otel-collector:4318/v1/metrics")
HOSTFS = os.getenv("HOST_ROOT_PATH", "/hostfs")
INTERVAL_SECONDS = int(os.getenv("TEMP_COLLECTION_INTERVAL", "15"))

_prev_idle = None
_prev_total = None


def read_hardware_temperature() -> tuple[float, str] | None:
    """Attempt to read real Linux kernel thermal zones or hwmon sensors."""
    patterns = [
        f"{HOSTFS}/sys/class/thermal/thermal_zone*/temp",
        f"{HOSTFS}/sys/class/hwmon/hwmon*/temp*_input",
    ]
    readings = []
    for pattern in patterns:
        for path in glob.glob(pattern):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    raw = int(fh.read().strip())
                celsius = raw / 1000.0 if raw > 200 else float(raw)
                if 5.0 <= celsius <= 120.0:
                    readings.append(celsius)
            except (OSError, ValueError):
                continue

    if readings:
        return round(max(readings), 2), "hardware_sensor"
    return None


def read_cpu_utilization_pct() -> float:
    """Compute host CPU utilization percentage from /proc/stat."""
    global _prev_idle, _prev_total
    stat_path = f"{HOSTFS}/proc/stat"
    try:
        with open(stat_path, "r", encoding="utf-8") as fh:
            first_line = fh.readline().strip()
        parts = [int(x) for x in first_line.split()[1:]]
        idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
        total = sum(parts)
        if _prev_total is None or total == _prev_total:
            _prev_idle, _prev_total = idle, total
            return 15.0
        delta_total = total - _prev_total
        delta_idle = idle - _prev_idle
        _prev_idle, _prev_total = idle, total
        usage = max(0.0, min(100.0, (1.0 - delta_idle / delta_total) * 100.0))
        return round(usage, 2)
    except (OSError, ValueError, ZeroDivisionError):
        return 15.0


def get_temperature_sample() -> tuple[float, str]:
    """Return temperature in Celsius and sensor mode."""
    hw = read_hardware_temperature()
    if hw is not None:
        return hw
    cpu_pct = read_cpu_utilization_pct()
    estimated = round(38.0 + (cpu_pct * 0.45), 2)
    return estimated, "ec2_thermal_estimate"


def send_otlp_temperature(temp_c: float, sensor_mode: str, host_name: str) -> None:
    """Send system_temperature_celsius Gauge metric to OpenTelemetry Collector via OTLP/HTTP JSON."""
    now_ns = str(time.time_ns())
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "ec2-host-thermal"}},
                        {"key": "host.name", "value": {"stringValue": host_name}},
                    ]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "taskflow.host.thermal", "version": "1.0.0"},
                        "metrics": [
                            {
                                "name": "system_temperature_celsius",
                                "description": "Host CPU/system temperature in Celsius",
                                "unit": "Cel",
                                "gauge": {
                                    "dataPoints": [
                                        {
                                            "timeUnixNano": now_ns,
                                            "asDouble": temp_c,
                                            "attributes": [
                                                {"key": "sensor_mode", "value": {"stringValue": sensor_mode}},
                                                {"key": "host", "value": {"stringValue": host_name}},
                                            ],
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }

    req = urllib.request.Request(
        OTLP_METRICS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"Unexpected OTLP status: {resp.status}")


def main() -> None:
    host_name = os.getenv("EC2_HOST_LABEL", socket.gethostname())
    print(f"[host-temp-exporter] Starting thermal telemetry loop -> {OTLP_METRICS_URL}")
    while True:
        try:
            temp_c, mode = get_temperature_sample()
            send_otlp_temperature(temp_c, mode, host_name)
        except (urllib.error.URLError, RuntimeError, OSError) as exc:
            print(f"[host-temp-exporter] Export warning: {exc}")
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
