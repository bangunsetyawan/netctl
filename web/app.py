#!/usr/bin/env python3
"""
web/app.py — Server Web Panel PWA + Background Telemetry Poller + UDP Syslog Receiver
-------------------------------------------------------------------------------------
Berjalan mandiri menggunakan Python Standard Library (0 dependency eksternal).
Cocok dijalankan langsung di server `smknuda2` (`http://100.98.131.115:8088` atau `http://10.10.11.74:8088`).

Komponen yang berjalan dalam 1 proses hemat RAM (~20-30 MB):
1. HTTP API & PWA Static Server (Default port :8088)
2. Remote Syslog UDP Receiver (Default port :5140) — menangkap log DHCP/Hotspot/PPPoE dari MikroTik RB750Gr3
3. Background Telemetry Poller (Setiap 60 detik) + Auto-Prune (14 hari)
"""
import argparse
import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TOOLS_DIR = BASE_DIR / "tools"
STATIC_DIR = Path(__file__).resolve().parent / "static"
sys.path.insert(0, str(TOOLS_DIR))

from config import get_env, load_inventory
from netctl import parse_pondok_queue, run_mikrotik_ssh
from olt_telemetry import get_onu_status
from telemetry_db import (
    get_analytics_report,
    init_db,
    prune_old_records,
    record_audit,
    record_syslog_event,
    setup_mikrotik_syslog,
    start_experiment,
    start_syslog_udp_server,
    stop_experiment,
    take_telemetry_snapshot,
)

# Cache ringan untuk status armada supaya buka halaman di HP terasa instan
_FLEET_CACHE = {"ts": 0, "data": None}
_CACHE_LOCK = threading.Lock()


def run_netctl_json(args_list: list, env_extra: dict = None, timeout: int = 90) -> dict:
    """Jalankan tools/netctl.py sebagai subprocess dengan --json dan kembalikan dict hasil."""
    cmd = [sys.executable, str(TOOLS_DIR / "netctl.py")] + args_list + ["--json"]
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    res = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    if res.returncode != 0:
        err_msg = res.stderr.strip() or res.stdout.strip() or f"Exit code {res.returncode}"
        raise RuntimeError(err_msg)
    out = res.stdout.strip()
    return json.loads(out) if out else {}


def get_fleet_status(force_refresh: bool = False) -> dict:
    now = time.time()
    with _CACHE_LOCK:
        if not force_refresh and _FLEET_CACHE["data"] and (now - _FLEET_CACHE["ts"] < 15):
            return _FLEET_CACHE["data"]

    drift_data = run_netctl_json(["drift"], timeout=240)
    try:
        pondok = parse_pondok_queue()
    except Exception as e:
        pondok = {"error": str(e)}

    try:
        snap = take_telemetry_snapshot(run_mikrotik_ssh, get_onu_status)
    except Exception as e:
        snap = {"error": str(e)}

    payload = {
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "olt": drift_data.get("olt", {}),
        "mikrotik_ppp_active": drift_data.get("mikrotik_ppp_active", {}),
        "routers": drift_data.get("routers", []),
        "pondok": pondok,
        "telemetry": snap.get("mikrotik", {}) if isinstance(snap, dict) else {},
    }
    with _CACHE_LOCK:
        _FLEET_CACHE["ts"] = time.time()
        _FLEET_CACHE["data"] = payload
    return payload


def background_telemetry_worker(interval_sec: int = 60):
    """Ambil snapshot telemetri setiap 60 detik & jalankan auto-prune setiap 6 jam."""
    last_prune = 0
    while True:
        try:
            take_telemetry_snapshot(run_mikrotik_ssh, get_onu_status)
            now = time.time()
            if now - last_prune > 21600:
                prune_old_records(days=14)
                last_prune = now
        except Exception:
            pass
        time.sleep(interval_sec)


class NetctlWebHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Jangan penuhi stdout dengan request statik
        pass

    def _send_json(self, data: dict, status: int = 200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _serve_static(self, rel_path: str):
        if rel_path in ("", "/"):
            rel_path = "index.html"
        else:
            rel_path = rel_path.lstrip("/")
        target = (STATIC_DIR / rel_path).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self.send_error(404, "File tidak ditemukan")
            return
        ctype, _ = mimetypes.guess_type(str(target))
        if not ctype:
            ctype = "application/octet-stream"
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        try:
            if path == "/api/status":
                force = qs.get("refresh", ["0"])[0] == "1"
                self._send_json({"ok": True, "data": get_fleet_status(force_refresh=force)})
            elif path == "/api/telemetry":
                hours = int(qs.get("hours", ["24"])[0])
                limit = int(qs.get("limit", ["60"])[0])
                self._send_json({"ok": True, "data": get_analytics_report(hours=hours, limit_events=limit)})
            elif path == "/api/inventory":
                self._send_json({"ok": True, "data": load_inventory()})
            else:
                self._serve_static(path)
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", "0"))
        body_raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            body = json.loads(body_raw) if body_raw else {}
        except Exception:
            body = {}

        try:
            if path == "/api/mode":
                preset = body.get("preset", "harian")
                targets = body.get("targets", ["all"])
                if isinstance(targets, str):
                    targets = [t.strip() for t in targets.split(",") if t.strip()]
                keep_hs = bool(body.get("keep_hotspot", False))
                apply_flag = bool(body.get("apply", False))

                cmd_args = ["mode", preset] + targets
                if keep_hs:
                    cmd_args.append("--keep-hotspot")
                if apply_flag:
                    cmd_args.append("--apply")

                res = run_netctl_json(cmd_args, timeout=120)
                if apply_flag:
                    record_audit("web-panel", f"mode_{preset}", ",".join(targets), "applied", f"KeepHS={keep_hs}")
                    with _CACHE_LOCK:
                        _FLEET_CACHE["ts"] = 0
                self._send_json({"ok": True, "applied": apply_flag, "result": res})

            elif path == "/api/sync":
                targets = body.get("targets", ["all"])
                if isinstance(targets, str):
                    targets = [t.strip() for t in targets.split(",") if t.strip()]
                apply_flag = bool(body.get("apply", False))
                cmd_args = ["sync"] + targets
                if apply_flag:
                    cmd_args.append("--apply")
                res = run_netctl_json(cmd_args, timeout=120)
                if apply_flag:
                    record_audit("web-panel", "sync", ",".join(targets), "applied", "Standarisasi drift dieksekusi")
                    with _CACHE_LOCK:
                        _FLEET_CACHE["ts"] = 0
                self._send_json({"ok": True, "applied": apply_flag, "result": res})

            elif path == "/api/ssid":
                slot = int(body.get("slot", 1))
                targets = body.get("targets", [])
                if isinstance(targets, str):
                    targets = [t.strip() for t in targets.split(",") if t.strip()]
                if not targets:
                    raise RuntimeError("Pilih minimal 1 target router.")
                apply_flag = bool(body.get("apply", False))

                cmd_args = ["ssid", "--slot", str(slot)]
                if body.get("name24"):
                    cmd_args += ["--name24", str(body["name24"]).strip()]
                if body.get("name5"):
                    cmd_args += ["--name5", str(body["name5"]).strip()]
                if body.get("enable") in ("on", "off"):
                    cmd_args += ["--enable", body["enable"]]
                if body.get("max_user"):
                    cmd_args += ["--max-user", str(int(body["max_user"]))]

                env_extra = {}
                pw = body.get("password")
                if pw is not None and str(pw).strip() != "":
                    env_extra["NETCTL_WEB_WPA_PASS"] = str(pw).strip()
                    cmd_args += ["--password-env", "NETCTL_WEB_WPA_PASS"]

                if apply_flag:
                    cmd_args.append("--apply")
                cmd_args += targets

                res = run_netctl_json(cmd_args, env_extra=env_extra, timeout=120)
                if apply_flag:
                    record_audit(
                        "web-panel",
                        f"ssid_slot{slot}",
                        ",".join(targets),
                        "applied",
                        f"name24={body.get('name24')} name5={body.get('name5')} enable={body.get('enable')}",
                    )
                    with _CACHE_LOCK:
                        _FLEET_CACHE["ts"] = 0
                self._send_json({"ok": True, "applied": apply_flag, "result": res})

            elif path == "/api/pondok":
                preset = body.get("preset", "status")
                apply_flag = bool(body.get("apply", False))
                cmd_args = ["pondok", preset]
                if preset == "custom":
                    if body.get("max_limit"):
                        cmd_args += ["--max-limit", str(body["max_limit"]).strip()]
                    if body.get("limit_at"):
                        cmd_args += ["--limit-at", str(body["limit_at"]).strip()]
                    if body.get("burst_limit"):
                        cmd_args += ["--burst-limit", str(body["burst_limit"]).strip()]
                if apply_flag:
                    cmd_args.append("--apply")
                res = run_netctl_json(cmd_args, timeout=30)
                if apply_flag:
                    after_lim = res.get("after", {}).get("max_limit", preset) if isinstance(res, dict) else preset
                    record_audit("web-panel", f"pondok_{preset}", "4_PONDOK", "applied", f"Max-limit={after_lim}")
                    with _CACHE_LOCK:
                        _FLEET_CACHE["ts"] = 0
                self._send_json({"ok": True, "applied": apply_flag, "result": res})

            elif path == "/api/experiment":
                act = body.get("action", "start")
                if act == "start":
                    name = str(body.get("name", "")).strip()
                    if not name:
                        raise RuntimeError("Nama eksperimen wajib diisi.")
                    mode_preset = str(body.get("mode_preset", "")).strip()
                    targets = str(body.get("targets", "all")).strip()
                    notes = str(body.get("notes", "")).strip()
                    snap = take_telemetry_snapshot(run_mikrotik_ssh, get_onu_status)
                    drops = snap["mikrotik"]["total_dropped_pkts"]
                    res = start_experiment(name, mode_preset=mode_preset, targets=targets, notes=notes, current_drops=drops)
                    self._send_json({"ok": True, "result": res})
                elif act == "stop":
                    res = stop_experiment()
                    self._send_json({"ok": True, "result": res})
                elif act == "snapshot":
                    snap = take_telemetry_snapshot(run_mikrotik_ssh, get_onu_status)
                    self._send_json({"ok": True, "result": snap})
                elif act == "setup-syslog":
                    apply_flag = bool(body.get("apply", False))
                    target_ip = str(body.get("syslog_ip", "10.10.11.74")).strip()
                    target_port = int(body.get("syslog_port", 5140))
                    res = setup_mikrotik_syslog(run_mikrotik_ssh, target_ip=target_ip, target_port=target_port, apply=apply_flag)
                    self._send_json({"ok": True, "result": res})
                else:
                    raise RuntimeError(f"Action eksperimen tidak dikenal: {act}")
            else:
                self._send_json({"ok": False, "error": f"Endpoint tidak ditemukan: {path}"}, status=404)
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)


def main():
    ap = argparse.ArgumentParser(description="SMKNUDA NetCtl Web Panel & Telemetry Daemon")
    ap.add_argument("--host", default=get_env("WEB_BIND_HOST", "0.0.0.0"), help="Bind IP (default 0.0.0.0)")
    ap.add_argument("--port", type=int, default=int(get_env("WEB_PORT", "8088") or "8088"), help="HTTP Port (default 8088)")
    ap.add_argument("--syslog-port", type=int, default=int(get_env("SYSLOG_PORT", "5140") or "5140"), help="UDP Syslog Port (default 5140)")
    ap.add_argument("--poll-interval", type=int, default=60, help="Interval snapshot telemetri detik (default 60)")
    ap.add_argument("--no-poller", action="store_true", help="Matikan background poller")
    ap.add_argument("--no-syslog", action="store_true", help="Matikan listener UDP syslog")
    args = ap.parse_args()

    init_db()

    if not args.no_syslog:
        try:
            start_syslog_udp_server(bind_ip=args.host, port=args.syslog_port)
            print(f"[+] Remote Syslog UDP Receiver aktif di {args.host}:{args.syslog_port}")
        except Exception as e:
            print(f"[!] Peringatan: Gagal bind UDP Syslog di port {args.syslog_port}: {e}")

    if not args.no_poller:
        t = threading.Thread(target=background_telemetry_worker, args=(args.poll_interval,), daemon=True)
        t.start()
        print(f"[+] Background Telemetry Poller aktif (interval {args.poll_interval}s, retensi 14 hari)")

    httpd = ThreadingHTTPServer((args.host, args.port), NetctlWebHandler)
    print(f"[+] SMKNUDA NetCtl Web Panel berjalan di http://{args.host}:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Menghentikan server...")
        httpd.server_close()


if __name__ == "__main__":
    main()
