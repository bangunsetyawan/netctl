#!/usr/bin/env python3
"""Pembaca konfigurasi .env dan inventory/devices.json untuk tools mikrotik-smk."""
import json
import os
import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
INVENTORY_PATH = BASE_DIR / "inventory" / "devices.json"


def load_env() -> dict:
    env = {}
    if ENV_PATH.exists():
        for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            env[k] = v
            os.environ.setdefault(k, v)
    return env


def get_env(key: str, default: str = "") -> str:
    load_env()
    return os.environ.get(key, default)


def load_inventory() -> dict:
    if INVENTORY_PATH.exists():
        return json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    return {}


def detect_web_port(host: str, preferred_ports=(8080, 80), timeout: float = 2.5) -> int:
    """Deteksi otomatis apakah web UI router GGC-Link aktif di port :8080 atau :80. Return 0 jika offline."""
    for _ in range(2):
        for port in preferred_ports:
            try:
                with socket.create_connection((host, int(port)), timeout=timeout):
                    return int(port)
            except OSError:
                continue
    return 0
