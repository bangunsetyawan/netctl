#!/usr/bin/env python3
"""
telemetry_db.py — Blackbox Recorder, Remote Syslog Receiver (UDP 5140), & Experiment Analyzer
----------------------------------------------------------------------------------------------
Menyimpan dan menganalisis log jaringan serta snapshot telemetri di luar MikroTik RB750Gr3
(0% beban ke Flash 16MB MikroTik, hemat disk dengan Auto-Prune 14 hari & Deduplikasi).

Fitur Utama:
1. SQLite WAL Mode (`data/telemetry.db`) dengan 4 tabel ringan:
   - `syslog_events`: Menyimpan log penting (DHCP gagal/conflict, Hotspot login/logout/drop, PPPoE flapping, Warning/Error) dengan deduplikasi beruntun (anti-spam).
   - `telemetry_snapshots`: Rekaman berkala (CPU/RAM MikroTik, Hotspot Active, DHCP Leases bound vs waiting/offered, Queue fq-codel packets & dropped packets, OLT ONU Rx Power).
   - `experiments`: Penanda waktu uji coba skenario/mode jaringan (start_ts, end_ts, name, mode_preset, notes).
   - `audit_log`: Riwayat seluruh aksi yang dijalankan lewat Web Panel maupun CLI netctl.py.
2. Auto-Diagnosis Engine (`diagnose_message`):
   - Menerjemahkan log mentah MikroTik menjadi kategori jelas: `DHCP_NO_IP`, `DHCP_CONFLICT`, `PPPOE_DROP`, `HOTSPOT_AUTH`, `QUEUE_DROP`, `SYSTEM_WARN`, atau `INFO`.
3. MikroTik Remote Logging Enabler (`setup_mikrotik_syslog`):
   - Memasang action syslog UDP ke server `smknuda2` (`10.10.11.74:5140`) secara idempoten khusus topik penting (`dhcp`, `hotspot`, `pppoe`, `warning`, `error`, `critical`).
"""
import datetime
import json
import os
import re
import socketserver
import sqlite3
import threading
import time
from pathlib import Path
from config import BASE_DIR, get_env

DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "telemetry.db"
RETENTION_DAYS = 14


def get_db_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db():
    with get_db_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS syslog_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                epoch INTEGER NOT NULL,
                src_ip TEXT,
                topic TEXT,
                severity TEXT,
                category TEXT,
                device_hint TEXT,
                message TEXT NOT NULL,
                repeat_count INTEGER DEFAULT 1
            );
            CREATE INDEX IF NOT EXISTS idx_syslog_epoch ON syslog_events(epoch DESC);
            CREATE INDEX IF NOT EXISTS idx_syslog_cat ON syslog_events(category, epoch DESC);

            CREATE TABLE IF NOT EXISTS telemetry_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                epoch INTEGER NOT NULL,
                cpu_load INTEGER,
                free_mem_mb REAL,
                hotspot_active INTEGER,
                pppoe_active INTEGER,
                dhcp_bound INTEGER,
                dhcp_waiting INTEGER,
                olt_online INTEGER,
                olt_total INTEGER,
                total_dropped_pkts INTEGER,
                queue_json TEXT,
                olt_json TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_snap_epoch ON telemetry_snapshots(epoch DESC);

            CREATE TABLE IF NOT EXISTS experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                mode_preset TEXT,
                targets TEXT,
                notes TEXT,
                start_ts TEXT NOT NULL,
                start_epoch INTEGER NOT NULL,
                end_ts TEXT,
                end_epoch INTEGER,
                baseline_drops INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                epoch INTEGER NOT NULL,
                actor TEXT,
                action TEXT NOT NULL,
                targets TEXT,
                status TEXT,
                summary TEXT
            );
            """
        )


def now_iso_and_epoch():
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    return now.isoformat(timespec="seconds"), int(now.timestamp())


def classify_syslog(raw_msg: str) -> dict:
    """Klasifikasikan baris syslog MikroTik ke dalam kategori diagnosa teknisi."""
    msg = raw_msg.strip()
    msg_clean = re.sub(r"^<\d+>", "", msg).strip()
    lower = msg_clean.lower()

    topic = "system"
    for t in ("dhcp", "hotspot", "pppoe", "wireless", "interface", "firewall", "system"):
        if t in lower:
            topic = t
            break

    severity = "info"
    category = "INFO"

    if "offering lease" in lower and "without success" in lower:
        severity = "warning"
        category = "DHCP_NO_IP"
    elif "conflict" in lower or "detected" in lower and "dhcp" in lower or "rogue" in lower:
        severity = "error"
        category = "DHCP_CONFLICT"
    elif "pool" in lower and ("empty" in lower or "exhausted" in lower or "no more addresses" in lower):
        severity = "critical"
        category = "DHCP_POOL_FULL"
    elif ("pppoe" in lower or "<pppoe-" in lower) and (
        "terminating" in lower or "disconnected" in lower or "down" in lower or "peer is not responding" in lower
    ):
        severity = "warning"
        category = "PPPOE_DROP"
    elif ("pppoe" in lower or "<pppoe-" in lower) and ("authenticated" in lower or "connected" in lower or "logged in" in lower):
        severity = "info"
        category = "PPPOE_UP"
    elif "hotspot" in lower and ("login failed" in lower or "radius timeout" in lower or "cannot" in lower):
        severity = "warning"
        category = "HOTSPOT_FAIL"
    elif "hotspot" in lower and ("logged in" in lower or "logged out" in lower):
        severity = "info"
        category = "HOTSPOT_SESSION"
    elif "error" in lower or "critical" in lower or "failure" in lower:
        severity = "error"
        category = "SYSTEM_WARN"
    elif "warning" in lower:
        severity = "warning"
        category = "SYSTEM_WARN"

    m_dev = re.search(r"(GGC-0[1-9]|HUAWEI-0[1-3]|KANTOR-SMK|([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}|172\.16\.\d+\.\d+|10\.10\.\d+\.\d+|192\.168\.\d+\.\d+)", msg_clean)
    device_hint = m_dev.group(1) if m_dev else ""

    return {
        "topic": topic,
        "severity": severity,
        "category": category,
        "device_hint": device_hint,
        "message": msg_clean[:500],
    }


def record_syslog_event(src_ip: str, raw_msg: str):
    """Simpan log ke SQLite dengan deduplikasi pintar jika pesan identik berulang dalam 120 detik terakhir."""
    info = classify_syslog(raw_msg)
    ts, epoch = now_iso_and_epoch()
    with get_db_conn() as conn:
        last = conn.execute(
            "SELECT id, message, epoch, repeat_count FROM syslog_events ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if last and last["message"] == info["message"] and (epoch - last["epoch"]) <= 120:
            conn.execute(
                "UPDATE syslog_events SET repeat_count = repeat_count + 1, ts = ?, epoch = ? WHERE id = ?",
                (ts, epoch, last["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO syslog_events (ts, epoch, src_ip, topic, severity, category, device_hint, message, repeat_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    ts,
                    epoch,
                    src_ip,
                    info["topic"],
                    info["severity"],
                    info["category"],
                    info["device_hint"],
                    info["message"],
                ),
            )


def record_audit(actor: str, action: str, targets: str, status: str, summary: str):
    ts, epoch = now_iso_and_epoch()
    with get_db_conn() as conn:
        conn.execute(
            "INSERT INTO audit_log (ts, epoch, actor, action, targets, status, summary) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ts, epoch, actor, action, targets, status, summary[:500]),
        )


def prune_old_records(days: int = RETENTION_DAYS) -> dict:
    """Bersihkan otomatis log dan snapshot yang lebih tua dari `days` (Default 14 hari)."""
    cutoff = int(time.time()) - (days * 86400)
    with get_db_conn() as conn:
        c1 = conn.execute("DELETE FROM syslog_events WHERE epoch < ?", (cutoff,)).rowcount
        c2 = conn.execute("DELETE FROM telemetry_snapshots WHERE epoch < ?", (cutoff,)).rowcount
    return {"deleted_syslog": c1, "deleted_snapshots": c2, "retention_days": days}


def parse_mikrotik_telemetry(run_ssh_fn) -> dict:
    """
    Tarik metrik kesehatan MikroTik RB750Gr3 dalam 1 sesi SSH cepat:
    - CPU load, Free Memory, Uptime
    - Hotspot Active count
    - PPPoE Active count
    - DHCP Leases: bound vs waiting/offered (indikator HP gagal dapat IP / konflik)
    - Simple Queue: byte, packet, dropped packet, rate pada tiap queue utama & PPPoE ruangan
    """
    cmd = (
        '/system resource print without-paging; '
        ':put "===HS==="; /ip hotspot active print count-only; '
        ':put "===PPP==="; /ppp active print count-only; '
        ':put "===DHCP==="; /ip dhcp-server lease print terse without-paging; '
        ':put "===QUEUE==="; /queue simple print stats terse without-paging; '
        ':put "===LOG==="; /log print without-paging where topics~"dhcp|hotspot|pppoe|warning|error"'
    )
    out = run_ssh_fn(cmd, timeout=12)
    sections = {}
    cur_key = "RES"
    buf = []
    for line in out.splitlines():
        if line.strip().startswith("===") and line.strip().endswith("==="):
            sections[cur_key] = "\n".join(buf)
            cur_key = line.strip().strip("=")
            buf = []
        else:
            buf.append(line)
    sections[cur_key] = "\n".join(buf)

    res_txt = sections.get("RES", "")
    m_cpu = re.search(r"cpu-load:\s*(\d+)%", res_txt)
    m_mem = re.search(r"free-memory:\s*([\d\.]+)MiB", res_txt)
    m_up = re.search(r"uptime:\s*([^\s]+)", res_txt)
    cpu_load = int(m_cpu.group(1)) if m_cpu else 0
    free_mem = float(m_mem.group(1)) if m_mem else 0.0
    uptime = m_up.group(1).strip() if m_up else "-"

    hs_txt = sections.get("HS", "").strip()
    hs_active = int(re.findall(r"\d+", hs_txt)[-1]) if re.findall(r"\d+", hs_txt) else 0

    ppp_txt = sections.get("PPP", "").strip()
    ppp_active = int(re.findall(r"\d+", ppp_txt)[-1]) if re.findall(r"\d+", ppp_txt) else 0

    dhcp_bound = 0
    dhcp_waiting = 0
    dhcp_anomalies = []
    for line in sections.get("DHCP", "").splitlines():
        line = line.strip()
        if not line:
            continue
        if "status=bound" in line:
            dhcp_bound += 1
        elif "status=offered" in line or "status=waiting" in line or "status=testing" in line or "status=busy" in line:
            dhcp_waiting += 1
            if "status=offered" in line or "status=busy" in line:
                m_ip = re.search(r"address=([^\s]+)", line)
                m_mac = re.search(r"mac-address=([^\s]+)", line)
                m_srv = re.search(r"server=([^\s]+)", line)
                m_st = re.search(r"status=([^\s]+)", line)
                dhcp_anomalies.append({
                    "ip": m_ip.group(1) if m_ip else "",
                    "mac": m_mac.group(1) if m_mac else "",
                    "server": m_srv.group(1) if m_srv else "",
                    "status": m_st.group(1) if m_st else "",
                })

    queues = []
    total_drops = 0
    for line in sections.get("QUEUE", "").splitlines():
        line = line.strip()
        if not line:
            continue
        m_name = re.search(r'name=([^\s]+)', line)
        m_rate = re.search(r'rate=([^\s]+)', line)
        m_pkts = re.search(r'packets=([^\s]+)', line)
        m_drops = re.search(r'dropped=([^\s]+)', line)
        m_bytes = re.search(r'bytes=([^\s]+)', line)
        if m_name:
            qname = m_name.group(1).strip('"')
            drops_str = m_drops.group(1) if m_drops else "0/0"
            d_parts = [int(x) for x in drops_str.split("/") if x.isdigit()]
            d_sum = sum(d_parts)
            # Jangan dobel hitung parent TOTAL_TRAFIC dan 2_SMK_PPPOE saat menjumlahkan drop leaf, atau simpan apa adanya
            if qname == "TOTAL_TRAFIC":
                total_drops = max(total_drops, d_sum)
            else:
                total_drops += d_sum
            queues.append({
                "name": qname,
                "rate": m_rate.group(1) if m_rate else "0/0",
                "packets": m_pkts.group(1) if m_pkts else "0/0",
                "dropped": drops_str,
                "dropped_sum": d_sum,
                "bytes": m_bytes.group(1) if m_bytes else "0/0",
            })

    # Ambil 25 baris terakhir log relevan dari buffer MikroTik jika ada anomali yang belum masuk UDP syslog
    recent_ros_logs = [ln.strip() for ln in sections.get("LOG", "").splitlines() if ln.strip()][-25:]

    return {
        "cpu_load": cpu_load,
        "free_mem_mb": free_mem,
        "uptime": uptime,
        "hotspot_active": hs_active,
        "pppoe_active": ppp_active,
        "dhcp_bound": dhcp_bound,
        "dhcp_waiting": dhcp_waiting,
        "dhcp_anomalies": dhcp_anomalies,
        "total_dropped_pkts": total_drops,
        "queues": queues,
        "recent_ros_logs": recent_ros_logs,
    }


def take_telemetry_snapshot(run_ssh_fn, olt_onus_fn) -> dict:
    """Ambil 1 snapshot lengkap (MikroTik + OLT) dan simpan ke SQLite."""
    init_db()
    ts, epoch = now_iso_and_epoch()
    mk = parse_mikrotik_telemetry(run_ssh_fn)
    try:
        onus = olt_onus_fn()
        olt_total = len(onus)
        olt_online = sum(1 for o in onus if str(o.get("status", "")).lower() == "up")
    except Exception:
        onus = []
        olt_total = 0
        olt_online = 0

    # Jika terdeteksi anomali DHCP (status=busy / conflict atau offered menggantung), otomatis catat ke syslog_events
    for anom in mk.get("dhcp_anomalies", []):
        if anom["status"] == "busy":
            record_syslog_event("10.10.10.1", f"dhcp,error DHCP IP Conflict (status=busy) pada IP {anom['ip']} server {anom['server']}")
        elif anom["status"] == "offered":
            record_syslog_event("10.10.10.1", f"dhcp,warning DHCP lease offered menggantung pada IP {anom['ip']} MAC {anom['mac']} ({anom['server']})")

    with get_db_conn() as conn:
        conn.execute(
            """
            INSERT INTO telemetry_snapshots (
                ts, epoch, cpu_load, free_mem_mb, hotspot_active, pppoe_active,
                dhcp_bound, dhcp_waiting, olt_online, olt_total, total_dropped_pkts,
                queue_json, olt_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ts,
                epoch,
                mk["cpu_load"],
                mk["free_mem_mb"],
                mk["hotspot_active"],
                mk["pppoe_active"],
                mk["dhcp_bound"],
                mk["dhcp_waiting"],
                olt_online,
                olt_total,
                mk["total_dropped_pkts"],
                json.dumps(mk["queues"]),
                json.dumps(onus),
            ),
        )

    return {
        "ts": ts,
        "epoch": epoch,
        "mikrotik": mk,
        "olt": {"online": olt_online, "total": olt_total, "onus": onus},
    }


def start_experiment(name: str, mode_preset: str = "", targets: str = "all", notes: str = "", current_drops: int = 0) -> dict:
    init_db()
    ts, epoch = now_iso_and_epoch()
    with get_db_conn() as conn:
        # Tutup eksperimen sebelumnya yang masih terbuka
        conn.execute(
            "UPDATE experiments SET end_ts = ?, end_epoch = ? WHERE end_epoch IS NULL",
            (ts, epoch),
        )
        cur = conn.execute(
            """
            INSERT INTO experiments (name, mode_preset, targets, notes, start_ts, start_epoch, baseline_drops)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, mode_preset, targets, notes, ts, epoch, current_drops),
        )
        exp_id = cur.lastrowid
    record_audit("netctl", "experiment_start", targets, "ok", f"Mulai eksperimen #{exp_id}: {name} ({mode_preset})")
    return {"id": exp_id, "name": name, "mode_preset": mode_preset, "start_ts": ts}


def stop_experiment() -> dict:
    init_db()
    ts, epoch = now_iso_and_epoch()
    with get_db_conn() as conn:
        active = conn.execute("SELECT * FROM experiments WHERE end_epoch IS NULL ORDER BY id DESC LIMIT 1").fetchone()
        if not active:
            return {"status": "no_active_experiment"}
        conn.execute("UPDATE experiments SET end_ts = ?, end_epoch = ? WHERE id = ?", (ts, epoch, active["id"]))
    record_audit("netctl", "experiment_stop", active["targets"] or "all", "ok", f"Selesai eksperimen #{active['id']}: {active['name']}")
    return {"status": "stopped", "id": active["id"], "name": active["name"], "end_ts": ts}


def get_analytics_report(hours: int = 24, limit_events: int = 50) -> dict:
    """Bangun laporan analitik eksperimen & log diagnosa untuk CLI Mus maupun Web Panel."""
    init_db()
    cutoff = int(time.time()) - (hours * 3600)
    with get_db_conn() as conn:
        events = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM syslog_events WHERE epoch >= ? ORDER BY id DESC LIMIT ?",
                (cutoff, limit_events),
            ).fetchall()
        ]
        cat_counts = {
            r["category"]: r["cnt"]
            for r in conn.execute(
                "SELECT category, SUM(repeat_count) as cnt FROM syslog_events WHERE epoch >= ? GROUP BY category",
                (cutoff,),
            ).fetchall()
        }
        snaps = [
            dict(r)
            for r in conn.execute(
                "SELECT ts, epoch, cpu_load, free_mem_mb, hotspot_active, pppoe_active, dhcp_bound, dhcp_waiting, olt_online, olt_total, total_dropped_pkts, queue_json FROM telemetry_snapshots WHERE epoch >= ? ORDER BY id DESC LIMIT 60",
                (cutoff,),
            ).fetchall()
        ]
        exps = [
            dict(r)
            for r in conn.execute("SELECT * FROM experiments ORDER BY id DESC LIMIT 10").fetchall()
        ]
        audits = [
            dict(r)
            for r in conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 25").fetchall()
        ]
        db_size_kb = round(DB_PATH.stat().st_size / 1024, 1) if DB_PATH.exists() else 0.0

    # Evaluasi eksperimen beserta metrik selama rentang waktunya
    now_ep = int(time.time())
    for ex in exps:
        s_ep = ex["start_epoch"]
        e_ep = ex["end_epoch"] or now_ep
        with get_db_conn() as conn:
            st = conn.execute(
                """
                SELECT COUNT(*) as samples,
                       AVG(cpu_load) as avg_cpu,
                       MAX(hotspot_active) as peak_hs,
                       MAX(total_dropped_pkts) - MIN(total_dropped_pkts) as delta_drops
                FROM telemetry_snapshots
                WHERE epoch BETWEEN ? AND ?
                """,
                (s_ep, e_ep),
            ).fetchone()
            ev_cnt = conn.execute(
                """
                SELECT COALESCE(SUM(repeat_count), 0) as anomalies
                FROM syslog_events
                WHERE epoch BETWEEN ? AND ? AND category != 'INFO' AND category != 'HOTSPOT_SESSION' AND category != 'PPPOE_UP'
                """,
                (s_ep, e_ep),
            ).fetchone()
        ex["metrics"] = {
            "duration_min": round((e_ep - s_ep) / 60, 1),
            "samples": st["samples"] if st else 0,
            "avg_cpu": round(st["avg_cpu"] or 0, 1) if st else 0,
            "peak_hotspot": st["peak_hs"] or 0 if st else 0,
            "delta_dropped_pkts": max(0, st["delta_drops"] or 0) if st else 0,
            "anomalies_count": ev_cnt["anomalies"] if ev_cnt else 0,
        }

    latest_queues = []
    if snaps and snaps[0].get("queue_json"):
        try:
            latest_queues = json.loads(snaps[0]["queue_json"])
        except Exception:
            latest_queues = []
    for s in snaps:
        s.pop("queue_json", None)

    return {
        "window_hours": hours,
        "db_size_kb": db_size_kb,
        "retention_days": RETENTION_DAYS,
        "category_counts": cat_counts,
        "latest_queues": latest_queues,
        "snapshots": snaps,
        "experiments": exps,
        "events": events,
        "audit_log": audits,
    }


def setup_mikrotik_syslog(run_ssh_fn, target_ip: str = "10.10.11.74", target_port: int = 5140, apply: bool = False) -> dict:
    """Konfigurasi MikroTik RB750Gr3 agar mengirim Remote Syslog UDP (dhcp,!debug, hotspot,!debug, pppoe,!debug, warning, error, critical) ke smknuda2."""
    if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", str(target_ip)):
        raise ValueError(f"Format IP syslog tidak valid: {target_ip}")
    target_port = int(target_port)
    if not (1 <= target_port <= 65535):
        raise ValueError(f"Port syslog tidak valid: {target_port}")
    check_cmd = '/system logging action print terse without-paging where name="smknuda2remote"; :put "===RULES==="; /system logging print terse without-paging where action="smknuda2remote"'
    out = run_ssh_fn(check_cmd)
    if not apply:
        return {
            "status": "dry_run",
            "target": f"{target_ip}:{target_port}",
            "current_config": out.strip(),
            "note": "Tambahkan --apply untuk memasang action remote syslog UDP ke smknuda2 (0% beban flash MikroTik).",
        }

    setup_cmd = (
        f':if ([:len [/system logging action find name="smknuda2remote"]] = 0) do={{ '
        f'/system logging action add name="smknuda2remote" target=remote remote={target_ip} remote-port={target_port} '
        f'}} else={{ '
        f'/system logging action set [find name="smknuda2remote"] target=remote remote={target_ip} remote-port={target_port} '
        f'}}; '
        f'/system logging remove [find action="smknuda2remote"]; '
        f':foreach t in={{"dhcp,!debug";"hotspot,!debug";"pppoe,!debug";"warning";"error";"critical"}} do={{ '
        f'/system logging add topics=$t action="smknuda2remote" '
        f'}}'
    )
    run_ssh_fn(setup_cmd)
    after = run_ssh_fn(check_cmd)
    record_audit("netctl", "setup_syslog", f"{target_ip}:{target_port}", "applied", "Remote syslog MikroTik -> smknuda2 diaktifkan")
    return {"status": "applied", "target": f"{target_ip}:{target_port}", "verified_config": after.strip()}


class SyslogUDPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        data = bytes.decode(self.request[0].strip(), errors="replace")
        src_ip = self.client_address[0]
        if data:
            try:
                record_syslog_event(src_ip, data)
            except Exception:
                pass


def start_syslog_udp_server(bind_ip: str = "0.0.0.0", port: int = 5140) -> socketserver.ThreadingUDPServer:
    """Jalankan listener UDP Syslog di background thread."""
    init_db()
    server = socketserver.ThreadingUDPServer((bind_ip, port), SyslogUDPHandler)
    server.daemon_threads = True
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server
