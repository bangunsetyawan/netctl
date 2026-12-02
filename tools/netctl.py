#!/usr/bin/env python3
"""
netctl.py — Mesin Operasi & Orkestrasi Fleksibel Jaringan SMK NU Darussalam
----------------------------------------------------------------------------
Prinsip Utama:
1. WAN1 (PPPoE GGC-01..09 / DHCP Lab) & WAN2 (Bridge VLAN 20) adalah jalur induk permanen dan TIDAK DIHAPUS.
2. Operasi harian/kondisional mengatur:
   - Deteksi Drift Lengkap: SSID1 (2.4G & 5G), SSID2 (2.4G & 5G), Channel, WAN2 Bridge VLAN 20, MTU WAN1 (1492), Port Web (:8080/:80), Comment /ppp secret MikroTik, dan Ringkasan OLT HIOSO.
   - Sinkronisasi Drift (sync): Standarisasi SSID1, Channel, MTU WAN1 (1492), serta sinkronisasi comment /ppp secret di MikroTik RB750Gr3 + verifikasi baca-ulang.
   - Mode Ruangan (mode): Harian (Hotspot VLAN 20) vs Fokus Ujian (SSID1 + DHCP Lokal) + verifikasi baca-ulang.
   - Custom SSID (ssid): Nama custom, ON/OFF, Open/WPA2 Password (mendukung --password-env / --password-stdin agar aman dari process list), Max User, Isolation.
   - Kebijakan Bandwidth Pondok (pondok): Cek status & ubah profil Queue 4_PONDOK di MikroTik RB750Gr3 (kbm / normal / custom).
3. Semua aksi yang mengubah konfigurasi wajib menyertakan flag `--apply` (Default = Dry-Run / Preview) dan dilindungi File Lock (`/tmp/netctl-smknuda.lock`).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from config import detect_web_port, get_env, load_inventory
from ggc_tool import GGCClient, get_session_token, parse_form_fields, parse_js_array, parse_tm
from ggc_vlan20_helper import (
    disable_local_dhcp_for_hotspot,
    get_wan_details,
    get_wlan_info,
)
from olt_telemetry import get_onu_status, get_system_info
from telemetry_db import (
    get_analytics_report,
    prune_old_records,
    record_audit,
    setup_mikrotik_syslog,
    start_experiment,
    stop_experiment,
    take_telemetry_snapshot,
)

LOCK_FILE = "/tmp/netctl-smknuda.lock"

VIEWID_MAP = {
    ("2.4G", 1): "IGD.LD1.WLAN1",
    ("2.4G", 2): "IGD.LD1.WLAN2",
    ("2.4G", 3): "IGD.LD1.WLAN3",
    ("2.4G", 4): "IGD.LD1.WLAN4",
    ("5G", 1): "IGD.LD1.WLAN5",
    ("5G", 2): "IGD.LD1.WLAN6",
    ("5G", 3): "IGD.LD1.WLAN7",
    ("5G", 4): "IGD.LD1.WLAN8",
}


@contextlib.contextmanager
def acquire_netctl_lock():
    """Cegah dua perintah mutasi netctl berjalan bersamaan."""
    fd = os.open(LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o666)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"Operasi netctl lain sedang berjalan (lock: {LOCK_FILE}). Tunggu hingga selesai.")
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def run_mikrotik_ssh(cmd_str: str, timeout: int = 10) -> str:
    """Jalankan perintah RouterOS CLI ke MikroTik RB750Gr3 via SSH key."""
    host = get_env("MIKROTIK_HOST", "10.10.10.1")
    port = get_env("MIKROTIK_SSH_PORT", "22")
    user = get_env("MIKROTIK_USER", "")
    if not user:
        raise RuntimeError("MIKROTIK_USER belum diatur di .env")
    res = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=5",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-p",
            str(port),
            f"{user}@{host}",
            cmd_str,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"SSH MikroTik gagal ({res.returncode}): {res.stderr.strip()}")
    return res.stdout


def get_mikrotik_ppp_state() -> dict:
    """Ambil daftar comment /ppp secret dan caller-id /ppp active dari MikroTik."""
    out = run_mikrotik_ssh('/ppp secret print terse without-paging; :put "===ACTIVE==="; /ppp active print terse without-paging')
    parts = out.split("===ACTIVE===")
    sec_raw = parts[0] if len(parts) > 0 else ""
    act_raw = parts[1] if len(parts) > 1 else ""

    secrets = {}
    for line in sec_raw.splitlines():
        line = line.strip()
        if not line:
            continue
        m_name = re.search(r'(?:^|\s)name=([^\s]+)', line)
        if not m_name:
            continue
        name = m_name.group(1).strip('"')
        m_comment = re.search(r'comment=(.*?)\s+name=', line)
        if not m_comment:
            m_c2 = re.search(r';;;\s*(.*?)\s+name=', line)
            comment = m_c2.group(1).strip() if m_c2 else ""
        else:
            comment = m_comment.group(1).strip().strip('"')
        secrets[name] = {"comment": comment}

    active = {}
    for line in act_raw.splitlines():
        line = line.strip()
        if not line:
            continue
        m_name = re.search(r'(?:^|\s)name=([^\s]+)', line)
        m_cid = re.search(r'caller-id=([^\s]+)', line)
        m_ip = re.search(r'address=([^\s]+)', line)
        m_up = re.search(r'uptime=([^\s]+)', line)
        if m_name:
            name = m_name.group(1).strip('"')
            active[name] = {
                "caller_id": m_cid.group(1).strip('"') if m_cid else "",
                "address": m_ip.group(1).strip('"') if m_ip else "",
                "uptime": m_up.group(1).strip('"') if m_up else "",
            }
    return {"secrets": secrets, "active": active}


def expected_ppp_comment(ep: dict, info: dict = None) -> str:
    """Bangun string comment standar untuk /ppp secret GGC-01..09 di MikroTik."""
    exp_s1 = ep.get("expected_ssid1", [])
    s1_24 = exp_s1[0] if len(exp_s1) >= 1 else ep["id"]
    s1_5 = exp_s1[1] if len(exp_s1) >= 2 else f"{s1_24}_5G"
    room_code = s1_24
    wan_mac = ep.get("mac_wan_observed")
    pon_mac = ep.get("mac_pon_observed")
    if not wan_mac:
        return f"{room_code} | SSID:{s1_24} & {s1_5} | kosong (siap besok)"
    pon_short = f"..{pon_mac[-5:].upper()}" if pon_mac and len(pon_mac) >= 5 else "-"
    return f"{room_code} | SSID:{s1_24} & {s1_5} | Hotspot smknuda@net VLAN 20 | WAN:{wan_mac.upper()} | PON:{pon_short}"


def set_wan1_pppoe_mtu(c: GGCClient, target_mtu: int = 1492) -> dict:
    """Ubah MTU WAN1 PPPoE pada GGC-Link ke target_mtu (1492) tanpa mengubah parameter WAN1 lainnya."""
    page = "net_ethwan_conf_t.gch"
    h = c.get_page(page)
    tm = parse_tm(h)
    wan_name = tm.get("IF_WANNAME1", "2_INTERNET_R_VID_")
    h1 = c.post_page(
        page,
        {
            "IF_ACTION": "wanctype",
            "IF_INDEX": "1",
            "IF_NAME": wan_name,
            "IF_MULTIDISPLAY": "0",
            "IF_TYPE": "PPPoE",
            "IF_PROTOCOL": "IPv4",
            "_SESSION_TOKEN": get_session_token(h),
        },
    )
    tm1 = parse_tm(h1)
    payload = parse_form_fields(h1)
    for k in parse_js_array(h1, "PPP_PARA"):
        payload[k + "1"] = "NULL"
    payload["IPMode1"] = "1"
    payload["TransType1"] = "PPPoE"
    payload["ATMLinkType1"] = "EoA"
    payload["UserName1"] = tm1.get("UserName1", "")
    payload["Password1"] = get_env("GGC_PPPOE_DEFAULT_PASS", "")
    payload["PPPoEACName1"] = tm1.get("PPPoEACName1", "")
    payload["PPPoEServiceName1"] = tm1.get("PPPoEServiceName1", "")
    payload["EnableProxy1"] = tm1.get("EnableProxy1", "0")
    if payload["EnableProxy1"] == "1":
        payload["MaxUser1"] = tm1.get("MaxUser1", "0")
    payload["EnablePassThrough1"] = tm1.get("EnablePassThrough1", "0")
    payload["AuthType1"] = tm1.get("AuthType1", "PAP,CHAP")
    payload["ConnTrigger1"] = tm1.get("ConnTrigger1", "AlwaysOn")
    payload["IsNAT1"] = tm1.get("IsNAT1", "1")
    payload["bitBind1"] = tm1.get("bitBind1", "")
    payload["dhcpEnable1"] = tm1.get("dhcpEnable1", "1")
    payload["MTU1"] = str(target_mtu)
    payload["StrServList1"] = tm1.get("StrServList1", "INTERNET")
    payload["DSCP1"] = tm1.get("DSCP1", "-1")
    payload["WBDMode1"] = tm1.get("WBDMode1", "0")
    payload["Priority1"] = tm1.get("Priority1", "0") if payload["WBDMode1"] == "2" else "0"
    payload["VLANID1"] = tm1.get("VLANID1") or "0"
    payload["MCVlANID1"] = tm1.get("MCVlANID1") or "-1"
    payload["Enable1"] = "1"
    payload["IsADSL1"] = "0"
    payload["IF_ACTION"] = "apply"
    payload["IF_IDLE"] = "edit"
    payload["IF_INDEX"] = "1"
    payload["IF_TYPE"] = "PPPoE"
    payload["IF_MULTIDISPLAY"] = "0"
    payload["_SESSION_TOKEN"] = get_session_token(h1)
    try:
        h2 = c.post_page(page, payload, timeout=10)
        tm2 = parse_tm(h2)
        return {"mtu": tm2.get("MTU1", str(target_mtu)), "error": tm2.get("IF_ERRORSTR")}
    except Exception as e:
        return {"mtu": str(target_mtu), "error": f"reconnect ({type(e).__name__})"}


def set_wlan_ssid_preserve_state(
    c: GGCClient,
    band: str,
    slot: int,
    ssid: str = None,
    enable: bool = None,
    max_user: int = None,
    vap_isolation: bool = None,
):
    """
    Ubah nama SSID / status ON-OFF / MaxUser pada slot SSID (1..4) tanpa merusak parameter lain.
    Jika firmware menolak simpan ESSID saat Enable=0, otomatis set ESSID dengan Enable=1 lalu kembalikan Enable=0.
    """
    viewid = VIEWID_MAP[(band, slot)]
    page = "net_wlan_essid_t.gch" if band == "2.4G" else "net_wlan_essid_t2.gch"
    h0 = c.get_page(page)
    p0 = parse_form_fields(h0)
    p0["IF_VIEWID"] = viewid
    p0["_SESSION_TOKEN"] = get_session_token(h0)
    h1 = c.post_page(page, p0)
    tm1 = parse_tm(h1)

    cur_enable = tm1.get("Enable") == "1"
    target_enable = cur_enable if enable is None else enable
    target_ssid = ssid if ssid is not None else tm1.get("ESSID", "")
    target_max = str(max_user) if max_user is not None else (tm1.get("MaxUserNum") or "32")
    if vap_isolation is None:
        target_iso = tm1.get("VapIsolationEnable") or "1"
    else:
        target_iso = "1" if vap_isolation else "0"

    def _apply_step(en_flag: bool, essid_val: str):
        hx = c.get_page(page)
        px = parse_form_fields(hx)
        px["IF_VIEWID"] = viewid
        px["_SESSION_TOKEN"] = get_session_token(hx)
        hy = c.post_page(page, px)
        tmy = parse_tm(hy)
        payload = parse_form_fields(hy)
        for k in parse_js_array(hy, "CONFIG_PARA"):
            payload[k] = "NULL"
        payload["Enable"] = "1" if en_flag else "0"
        payload["ESSID"] = essid_val
        payload["ESSIDHideEnable"] = tmy.get("ESSIDHideEnable", "0") or "0"
        payload["VapIsolationEnable"] = target_iso
        payload["MaxUserNum"] = target_max
        payload["InstExist"] = "1"
        payload["Priority"] = tmy.get("Priority", "0") or "0"
        payload["IF_VIEWID"] = viewid
        payload["IF_ACTION"] = "apply"
        payload["IF_CONFIGTAG"] = "Y"
        payload["_SESSION_TOKEN"] = get_session_token(hy)
        hz = c.post_page(page, payload)
        return parse_tm(hz)

    if ssid is not None and ssid != tm1.get("ESSID") and not target_enable:
        _apply_step(True, target_ssid)
        tm_res = _apply_step(False, target_ssid)
    else:
        tm_res = _apply_step(target_enable, target_ssid)

    return {
        "band": band,
        "slot": slot,
        "viewid": viewid,
        "error": tm_res.get("IF_ERRORSTR"),
        "enable": tm_res.get("Enable"),
        "ssid": tm_res.get("ESSID"),
        "max_user": tm_res.get("MaxUserNum"),
    }


def set_wlan_security(c: GGCClient, band: str, slot: int, password: str = None):
    """Atur security SSID ke Open (jika password=None/'open') atau WPA2-PSK."""
    viewid = VIEWID_MAP[(band, slot)]
    page = "net_wlan_secrity_t.gch" if band == "2.4G" else "net_wlan_secrity_t2.gch"
    h0 = c.get_page(page)
    p0 = parse_form_fields(h0)
    p0["IF_VIEWID"] = viewid
    p0["_SESSION_TOKEN"] = get_session_token(h0)
    h1 = c.post_page(page, p0)
    payload = parse_form_fields(h1)
    for k in parse_js_array(h1, "CONFIG_PARA"):
        payload[k] = "NULL"

    if not password or password.lower() == "open":
        payload["BeaconType"] = "None"
        payload["IF_PSKTAG"] = "N"
    else:
        payload["BeaconType"] = "11i"
        payload["IEEE11iAuthenticationMode"] = "PSKAuthentication"
        payload["IEEE11iEncryptionModes"] = "AESEncryption"
        payload["KeyPassphrase"] = password
        payload["IF_PSKTAG"] = "Y"

    payload["IF_ACTION"] = "apply"
    payload["IF_CONFIGTAG"] = "Y"
    payload["IF_WEPKEYTAG"] = "N"
    payload["IF_VIEWID"] = viewid
    payload["_SESSION_TOKEN"] = get_session_token(h1)
    h2 = c.post_page(page, payload)
    tm2 = parse_tm(h2)
    return {"band": band, "slot": slot, "beacon": tm2.get("BeaconType"), "err": tm2.get("IF_ERRORSTR")}


def set_local_dhcp_server(c: GGCClient, enable: bool):
    """Nyalakan (enable=True untuk Mode Ujian/Router) atau Matikan (enable=False untuk Mode Hotspot) DHCP lokal GGC-Link."""
    if not enable:
        for attempt in range(2):
            try:
                disable_local_dhcp_for_hotspot(c)
                return
            except Exception:
                if attempt == 0:
                    time.sleep(3.0)
                else:
                    raise
        return
    page_d = "net_dhcp_dynamic_t.gch"
    hd = c.get_page(page_d)
    tmd = parse_tm(hd)
    pd = parse_form_fields(hd)
    for k in parse_js_array(hd, "DHCP_PARA"):
        pd[k] = tmd.get(k, "NULL")
    pd["ServerEnable"] = "1"
    pd["RelayEnable"] = "0"
    pd["DNSServer1"] = "10.10.10.1"
    pd["DNSServer2"] = "1.1.1.1"
    pd["DnsServerSource"] = "0"
    pd["IF_ACTION"] = "apply"
    pd["_SESSION_TOKEN"] = get_session_token(hd)
    c.post_page(page_d, pd)


def reboot_ggc_router(c: GGCClient):
    """Kirim perintah reboot bersih (IF_ACTION=devrestart) ke ONT GGC-Link."""
    page = "manager_dev_conf_t.gch"
    h = c.get_page(page)
    payload = parse_form_fields(h)
    payload["IF_ACTION"] = "devrestart"
    payload["_SESSION_TOKEN"] = get_session_token(h)
    try:
        c.post_page(page, payload)
    except Exception:
        # Router bisa langsung memutus koneksi saat mulai reboot
        pass


def resolve_targets(target_args: list) -> list:
    inv = load_inventory()
    all_eps = [ep for ep in inv.get("endpoints_pppoe_and_lab", []) if ep.get("type") == "ggclink"]
    if not target_args or "all" in [t.lower() for t in target_args]:
        return all_eps
    wanted = {t.upper() for t in target_args}
    selected = [ep for ep in all_eps if ep["id"].upper() in wanted or ep["ip"] in target_args]
    return selected


def inspect_router(ep: dict, check_wan: bool = True, mk_state: dict = None) -> dict:
    host = ep["ip"]
    # Jika router ini PPPoE (GGC-* / KANTOR-SMK) dan kita punya tabel active PPPoE MikroTik, lewati instan jika sedang tidak aktif di PPPoE!
    if mk_state and mk_state.get("active") and ep["id"].startswith(("GGC-", "KANTOR-")):
        if ep["id"] not in mk_state["active"]:
            return {"id": ep["id"], "room": ep["room"], "ip": host, "reachable": False, "error": "PPPoE tidak aktif"}
    port = detect_web_port(host)
    if not port:
        return {"id": ep["id"], "room": ep["room"], "ip": host, "reachable": False, "error": "Port :8080/:80 tidak merespons"}
    c = GGCClient(host, port=port)
    try:
        c.login()
        w24 = parse_tm(c.get_page("net_11n_conf_t.gch"))
        w5 = parse_tm(c.get_page("net_11n_conf_t2.gch"))
        w1_24 = get_wlan_info(c, "2.4G", "IGD.LD1.WLAN1")
        w2_24 = get_wlan_info(c, "2.4G", "IGD.LD1.WLAN2")
        w1_5 = get_wlan_info(c, "5G", "IGD.LD1.WLAN5")
        w2_5 = get_wlan_info(c, "5G", "IGD.LD1.WLAN6")

        has_v20 = True
        wan1_mtu = None
        wans = []
        if check_wan:
            wans = get_wan_details(c, quiet=True)
            has_v20 = any(str(w.get("vlan")) == "20" and w.get("type") == "BRIDGE" for w in wans)
            for w in wans:
                if w.get("idx") == 1 or (w.get("type") == "PPPoE" and "INTERNET" in str(w.get("serv", ""))):
                    wan1_mtu = w.get("mtu")
                    break

        drifts = []
        exp_s1 = ep.get("expected_ssid1", [])
        if len(exp_s1) == 2:
            if w1_24.get("ssid") != exp_s1[0]:
                drifts.append(f"SSID1_2.4G='{w1_24.get('ssid')}' (target '{exp_s1[0]}')")
            if w1_5.get("ssid") != exp_s1[1]:
                drifts.append(f"SSID1_5G='{w1_5.get('ssid')}' (target '{exp_s1[1]}')")

        exp_s2 = ep.get("expected_ssid2", [])
        if len(exp_s2) == 2:
            if w2_24.get("ssid") != exp_s2[0]:
                drifts.append(f"SSID2_2.4G='{w2_24.get('ssid')}' (target '{exp_s2[0]}')")
            if w2_5.get("ssid") != exp_s2[1]:
                drifts.append(f"SSID2_5G='{w2_5.get('ssid')}' (target '{exp_s2[1]}')")

        if ep.get("target_ch24") and str(w24.get("Channel")) != str(ep["target_ch24"]):
            drifts.append(f"Ch2.4G={w24.get('Channel')} (target {ep['target_ch24']})")
        if ep.get("target_ch5") and str(w5.get("Channel")) != str(ep["target_ch5"]):
            drifts.append(f"Ch5G={w5.get('Channel')} (target {ep['target_ch5']})")

        if check_wan:
            if not has_v20:
                drifts.append("WAN2 Bridge VLAN 20 belum ada")
            if ep["id"].startswith("GGC-") and wan1_mtu and str(wan1_mtu) != "1492":
                drifts.append(f"WAN1_MTU={wan1_mtu} (target 1492)")

        target_port = 80 if ep["id"] == "LAB-KOMPUTER" else ep.get("target_web_port", 8080)
        if ep["id"].startswith("GGC-") and int(port) != int(target_port):
            drifts.append(f"WebPort=:{port} (standar :{target_port} firmware/ACS)")

        ppp_comment_actual = None
        ppp_comment_target = None
        if mk_state and ep["id"].startswith("GGC-"):
            sec_info = mk_state.get("secrets", {}).get(ep["id"])
            if sec_info:
                ppp_comment_actual = sec_info.get("comment", "")
                ppp_comment_target = expected_ppp_comment(ep)
                if ppp_comment_actual != ppp_comment_target:
                    drifts.append(f"PPP_Comment='{ppp_comment_actual}' (target '{ppp_comment_target}')")

        return {
            "id": ep["id"],
            "room": ep["room"],
            "ip": host,
            "port": port,
            "reachable": True,
            "ch24": w24.get("Channel"),
            "ch5": w5.get("Channel"),
            "ssid1_24": w1_24,
            "ssid1_5": w1_5,
            "ssid2_24": w2_24,
            "ssid2_5": w2_5,
            "vlan20_bridge": has_v20,
            "wan1_mtu": wan1_mtu,
            "ppp_comment": ppp_comment_actual,
            "ppp_comment_target": ppp_comment_target,
            "drifts": drifts,
        }
    except Exception as e:
        return {"id": ep["id"], "room": ep["room"], "ip": host, "reachable": False, "error": str(e)}
    finally:
        c.logout()


def cmd_drift(args):
    eps = resolve_targets(args.targets)
    mk_state = None
    try:
        mk_state = get_mikrotik_ppp_state()
    except Exception as e:
        mk_state = {"error": str(e), "secrets": {}, "active": {}}

    olt_summary = {}
    try:
        olt_sys = get_system_info()
        olt_onus = get_onu_status()
        up_onus = sum(1 for o in olt_onus if o.get("status", "").lower() == "up")
        olt_summary = {
            "online_onus": up_onus,
            "total_onus": len(olt_onus),
            "uptime": olt_sys.get("uptime", "-"),
            "onus": olt_onus,
        }
    except Exception as e:
        olt_summary = {"error": str(e)}

    with ThreadPoolExecutor(max_workers=11) as pool:
        reports = list(pool.map(lambda ep: inspect_router(ep, check_wan=True, mk_state=mk_state), eps))
    if args.json:
        print(json.dumps({"olt": olt_summary, "mikrotik_ppp_active": mk_state.get("active", {}), "routers": reports}, indent=2))
        return

    print("==============================================================================================================")
    print("                         DETEKSI DRIFT & STATUS ARMADA GGC-LINK + OLT + MIKROTIK                              ")
    print("==============================================================================================================")
    if "online_onus" in olt_summary:
        print(f" OLT HIOSO (10.10.10.4): {olt_summary['online_onus']}/{olt_summary['total_onus']} ONU Online | Uptime: {olt_summary['uptime']}")
    elif "error" in olt_summary:
        print(f" OLT HIOSO (10.10.10.4): gagal baca telemetri ({olt_summary['error']})")
    print("--------------------------------------------------------------------------------------------------------------")
    for r in reports:
        if not r.get("reachable"):
            print(f" [-] {r['id']:<12} ({r['ip']}) : OFFLINE")
            continue
        s1 = (
            f"{r['ssid1_24'].get('ssid')} / {r['ssid1_5'].get('ssid')} "
            f"({'ON' if r['ssid1_24'].get('enable')=='1' else 'OFF'})"
        )
        s2 = (
            f"{r['ssid2_24'].get('ssid')} / {r['ssid2_5'].get('ssid')} "
            f"({'ON' if r['ssid2_24'].get('enable')=='1' else 'OFF'})"
        )
        v20_str = "V20:YES" if r.get("vlan20_bridge") else "V20:NO "
        mtu_str = f"MTU:{r.get('wan1_mtu') or '-'}"
        status_tag = "[DRIFT]" if r["drifts"] else "[OK]   "
        print(
            f" {status_tag} {r['id']:<10} {r['ip']}:{r['port']:<5} | Ch:{r['ch24']}/{r['ch5']:<4} | "
            f"{v20_str} | {mtu_str:<8} | SSID1:{s1:<30} | SSID2:{s2}"
        )
        for d in r["drifts"]:
            print(f"         ↳ Selisih: {d}")
    print("==============================================================================================================")


def cmd_sync(args):
    with acquire_netctl_lock():
        eps = resolve_targets(args.targets)
        mk_state = None
        try:
            mk_state = get_mikrotik_ppp_state()
        except Exception:
            mk_state = None

        results = []
        for ep in eps:
            info = inspect_router(ep, check_wan=True, mk_state=mk_state)
            if not info.get("reachable"):
                results.append({"id": ep["id"], "ip": ep["ip"], "status": "offline"})
                if not args.json:
                    print(f"[-] {ep['id']} ({ep['ip']}) OFFLINE, dilewati.")
                continue

            fixable_drifts = [d for d in info["drifts"] if not d.startswith("WebPort=")]
            unfixable_drifts = [d for d in info["drifts"] if d.startswith("WebPort=")]

            if not info["drifts"]:
                results.append({"id": ep["id"], "ip": ep["ip"], "port": info["port"], "status": "ok", "drifts": []})
                if not args.json:
                    print(f"[OK] {ep['id']} ({ep['ip']}:{info['port']}) sudah 100% sesuai standar.")
                continue

            if not args.json:
                print(f"[*] {ep['id']} ({ep['ip']}:{info['port']}) ditemukan drift: {', '.join(info['drifts'])}")
            if not args.apply:
                results.append(
                    {
                        "id": ep["id"],
                        "ip": ep["ip"],
                        "port": info["port"],
                        "status": "dry_run",
                        "drifts": info["drifts"],
                        "fixable": fixable_drifts,
                    }
                )
                if not args.json:
                    print(f"    (Dry-Run) Tambahkan --apply untuk mengeksekusi perbaikan pada {ep['id']}.")
                continue

            actions_taken = []
            c = GGCClient(ep["ip"], port=info["port"])
            c.login()
            try:
                exp_s1 = ep.get("expected_ssid1", [])
                if len(exp_s1) == 2:
                    if info["ssid1_24"].get("ssid") != exp_s1[0]:
                        res = set_wlan_ssid_preserve_state(c, "2.4G", 1, ssid=exp_s1[0])
                        actions_taken.append(f"SSID1_2.4G->'{res['ssid']}'")
                        if not args.json:
                            print(f"    + SSID1 2.4G diubah ke '{res['ssid']}' (Enable={res['enable']})")
                    if info["ssid1_5"].get("ssid") != exp_s1[1]:
                        res = set_wlan_ssid_preserve_state(c, "5G", 1, ssid=exp_s1[1])
                        actions_taken.append(f"SSID1_5G->'{res['ssid']}'")
                        if not args.json:
                            print(f"    + SSID1 5G   diubah ke '{res['ssid']}' (Enable={res['enable']})")

                exp_s2 = ep.get("expected_ssid2", [])
                if len(exp_s2) == 2:
                    if info["ssid2_24"].get("ssid") != exp_s2[0]:
                        res = set_wlan_ssid_preserve_state(c, "2.4G", 2, ssid=exp_s2[0])
                        actions_taken.append(f"SSID2_2.4G->'{res['ssid']}'")
                        if not args.json:
                            print(f"    + SSID2 2.4G diubah ke '{res['ssid']}' (Enable={res['enable']})")
                    if info["ssid2_5"].get("ssid") != exp_s2[1]:
                        res = set_wlan_ssid_preserve_state(c, "5G", 2, ssid=exp_s2[1])
                        actions_taken.append(f"SSID2_5G->'{res['ssid']}'")
                        if not args.json:
                            print(f"    + SSID2 5G   diubah ke '{res['ssid']}' (Enable={res['enable']})")

                t_ch24 = ep.get("target_ch24")
                if t_ch24 and str(info["ch24"]) != str(t_ch24):
                    c.set_radio("2.4G", channel=str(t_ch24), bw="20Mhz", radio_on=True, standard="g,n", dtim=3, txpower="80%", sgi=True)
                    actions_taken.append(f"Ch2.4G->{t_ch24}")
                    if not args.json:
                        print(f"    + Radio 2.4G diatur ke Channel {t_ch24} (20MHz)")

                t_ch5 = ep.get("target_ch5")
                if t_ch5 and str(info["ch5"]) != str(t_ch5):
                    sideband = "Upper" if int(t_ch5) in (36, 44, 149, 157) else "Lower"
                    c.set_radio("5G", channel=str(t_ch5), bw="40Mhz", sideband=sideband, radio_on=True, dtim=3, txpower="100%", sgi=True)
                    actions_taken.append(f"Ch5G->{t_ch5}")
                    if not args.json:
                        print(f"    + Radio 5G   diatur ke Channel {t_ch5} (40MHz)")

                if ep["id"].startswith("GGC-") and info.get("wan1_mtu") and str(info["wan1_mtu"]) != "1492":
                    mres = set_wan1_pppoe_mtu(c, 1492)
                    actions_taken.append(f"WAN1_MTU->{mres['mtu']}")
                    if not args.json:
                        print(f"    + WAN1 PPPoE MTU diatur ke 1492 (status={mres['error']})")
                    time.sleep(2)
            finally:
                c.logout()

            if info.get("ppp_comment_target") and info.get("ppp_comment") != info.get("ppp_comment_target"):
                new_c = info["ppp_comment_target"].replace('"', '\\"')
                run_mikrotik_ssh(f'/ppp secret set [find name="{ep["id"]}"] comment="{new_c}"')
                actions_taken.append("PPP_Comment_Synced")
                if not args.json:
                    print(f"    + MikroTik /ppp secret {ep['id']} comment disinkronkan: \"{info['ppp_comment_target']}\"")

            # Baca ulang (read-back verification)
            mk_after = None
            try:
                mk_after = get_mikrotik_ppp_state()
            except Exception:
                pass
            verified = inspect_router(ep, check_wan=True, mk_state=mk_after)
            results.append(
                {
                    "id": ep["id"],
                    "ip": ep["ip"],
                    "port": info["port"],
                    "status": "applied",
                    "actions": actions_taken,
                    "remaining_drifts": verified.get("drifts", []),
                    "unfixable_notes": unfixable_drifts,
                }
            )
            if not args.json:
                rem = verified.get("drifts", [])
                print(f"    [Verifikasi Baca-Ulang] Sisa drift pada {ep['id']}: {rem if rem else '0 (BERSIH)'}")

        if args.json:
            print(json.dumps(results, indent=2))


def get_mikrotik_vlan20_state() -> dict:
    """Baca status Hotspot Server (hs-smknuda) & Firewall Blokir Internet VLAN 20 di RB750Gr3."""
    hs_out = run_mikrotik_ssh('/ip hotspot print terse where name="hs-smknuda"')
    fw_out = run_mikrotik_ssh(
        '/ip firewall filter print terse where chain=forward in-interface=br-hotspot-vlan20 out-interface=ether1-WAN action=drop'
    )
    hs_disabled = (" X " in f" {hs_out} ") or ("disabled=yes" in hs_out)
    fw_disabled = (" X " in f" {fw_out} ") or ("disabled=yes" in fw_out)
    return {
        "hotspot_enabled": not hs_disabled,
        "internet_blocked": not fw_disabled,
        "raw_hs": hs_out.strip(),
        "raw_fw": fw_out.strip(),
    }


def set_mikrotik_vlan20_mode(mode: str) -> dict:
    """Toggle Hotspot Server (hs-smknuda), Firewall Blokir Internet VLAN 20 & PPPoE Kelas, & DNS Probe [UJIAN-PROBE] di RB750Gr3."""
    if mode == "ujian":
        run_mikrotik_ssh(
            '/ip hotspot set [find name="hs-smknuda"] disabled=yes; '
            '/ip firewall filter set [find chain=forward in-interface=br-hotspot-vlan20 out-interface=ether1-WAN action=drop] disabled=no; '
            '/ip firewall filter set [find chain=forward src-address-list=UJIAN_PPPOE_KELAS out-interface=ether1-WAN action=drop] disabled=no; '
            '/ip dns static set [find comment~"UJIAN-PROBE"] disabled=no; '
            '/ip dns cache flush'
        )
    elif mode == "harian":
        run_mikrotik_ssh(
            '/ip firewall filter set [find chain=forward in-interface=br-hotspot-vlan20 out-interface=ether1-WAN action=drop] disabled=yes; '
            '/ip firewall filter set [find chain=forward src-address-list=UJIAN_PPPOE_KELAS out-interface=ether1-WAN action=drop] disabled=yes; '
            '/ip dns static set [find comment~"UJIAN-PROBE"] disabled=yes; '
            '/ip dns cache flush; '
            '/ip hotspot set [find name="hs-smknuda"] disabled=no'
        )
    else:
        raise ValueError(f"Mode MikroTik tidak dikenal: {mode}")
    return get_mikrotik_vlan20_state()


def cmd_mode(args):
    with acquire_netctl_lock():
        mode = args.preset.lower()
        eps = resolve_targets(args.targets)
        is_all = (not args.targets) or any(t.lower() == "all" for t in args.targets)
        toggle_mk = (is_all or args.mikrotik) and (not args.no_mikrotik)
        results = []

        if not args.json:
            mk_now = get_mikrotik_vlan20_state()
            print(
                f"[*] MikroTik VLAN 20 saat ini: Hotspot={'ON' if mk_now['hotspot_enabled'] else 'OFF'} | "
                f"Blokir Internet={'ON' if mk_now['internet_blocked'] else 'OFF'} | "
                f"Toggle MikroTik={'YA' if toggle_mk else 'TIDAK (target parsial; tambah --mikrotik jika ingin ikut)'}"
            )

        for ep in eps:
            info = inspect_router(ep, check_wan=False)
            if not info.get("reachable"):
                results.append({"id": ep["id"], "ip": ep["ip"], "status": "offline"})
                if not args.json:
                    print(f"[-] {ep['id']} ({ep['ip']}) OFFLINE, dilewati.")
                continue

            ujian_ssid = ep.get("ujian_ssid") or f"CBT_{ep.get('expected_ssid1', [ep['id']])[0]}"
            ujian_pass = ep.get("ujian_password") or "open"
            hs_24, hs_5 = ep.get("expected_ssid2", ["smknuda@net", "smknuda@net_5G"])

            if not args.json:
                if mode == "ujian":
                    print(
                        f"[*] Target {ep['id']} ({ep['ip']}:{info['port']}) -> Mode 'UJIAN' (Bridge VLAN 20) | "
                        f"SSID2 2.4G/5G='{ujian_ssid}' (WPA2) | SSID1=OFF | DHCP Lokal=OFF"
                    )
                else:
                    print(
                        f"[*] Target {ep['id']} ({ep['ip']}:{info['port']}) -> Mode 'HARIAN' (Hotspot VLAN 20) | "
                        f"SSID2='{hs_24}' / '{hs_5}' (OPEN) | SSID1=OFF | DHCP Lokal=OFF"
                    )
            if not args.apply:
                results.append(
                    {
                        "id": ep["id"],
                        "ip": ep["ip"],
                        "port": info["port"],
                        "status": "dry_run",
                        "target_mode": mode,
                        "target_ssid2_24": ujian_ssid if mode == "ujian" else hs_24,
                        "target_ssid2_5": ujian_ssid if mode == "ujian" else hs_5,
                        "target_security": "WPA2-PSK" if (mode == "ujian" and ujian_pass != "open") else "OPEN",
                    }
                )
                if not args.json:
                    print("    (Dry-Run) Tambahkan --apply untuk menerapkan perubahan mode.")
                continue

            c = GGCClient(ep["ip"], port=info["port"])
            c.login()
            try:
                if mode == "harian":
                    set_wlan_ssid_preserve_state(c, "2.4G", 1, enable=False)
                    set_wlan_ssid_preserve_state(c, "5G", 1, enable=False)
                    set_wlan_ssid_preserve_state(c, "2.4G", 2, ssid=hs_24, enable=True)
                    set_wlan_ssid_preserve_state(c, "5G", 2, ssid=hs_5, enable=True)
                    set_wlan_security(c, "2.4G", 2, "open")
                    set_wlan_security(c, "5G", 2, "open")
                    time.sleep(2.5)
                    if ep["id"] != "LAB-KOMPUTER":
                        set_local_dhcp_server(c, enable=False)
                    if not args.json:
                        print(f"    + {ep['id']}: SSID2='{hs_24}'/'{hs_5}' (OPEN, ON) | SSID1=OFF | DHCP Lokal=OFF")
                elif mode == "ujian":
                    set_wlan_ssid_preserve_state(c, "2.4G", 1, enable=False)
                    set_wlan_ssid_preserve_state(c, "5G", 1, enable=False)
                    set_wlan_ssid_preserve_state(c, "2.4G", 2, ssid=ujian_ssid, enable=True)
                    set_wlan_ssid_preserve_state(c, "5G", 2, ssid=ujian_ssid, enable=True)
                    set_wlan_security(c, "2.4G", 2, ujian_pass)
                    set_wlan_security(c, "5G", 2, ujian_pass)
                    time.sleep(2.5)
                    if ep["id"] != "LAB-KOMPUTER":
                        set_local_dhcp_server(c, enable=False)
                    if not args.json:
                        print(f"    + {ep['id']}: SSID2 2.4G/5G='{ujian_ssid}' (WPA2, ON) | SSID1=OFF | DHCP Lokal=OFF")
                if not args.no_reboot:
                    reboot_ggc_router(c)
                    if not args.json:
                        print(f"    + {ep['id']}: Perintah REBOOT dikirim (agar modul Wi-Fi/WPA2 fresh).")
                else:
                    time.sleep(2.0)
            finally:
                try:
                    c.logout()
                except Exception:
                    pass

            if args.no_reboot:
                after = inspect_router(ep, check_wan=False)
                results.append(
                    {
                        "id": ep["id"],
                        "ip": ep["ip"],
                        "port": info["port"],
                        "status": "applied",
                        "mode": mode,
                        "ssid1_enable": after.get("ssid1_24", {}).get("enable"),
                        "ssid2_24": after.get("ssid2_24", {}),
                        "ssid2_5": after.get("ssid2_5", {}),
                    }
                )
                if not args.json:
                    s2_24 = after.get("ssid2_24", {})
                    s2_5 = after.get("ssid2_5", {})
                    print(
                        f"    [Verifikasi Baca-Ulang] {ep['id']}: SSID1={'ON' if after.get('ssid1_24', {}).get('enable')=='1' else 'OFF'} | "
                        f"SSID2 2.4G='{s2_24.get('ssid')}' ({'ON' if s2_24.get('enable')=='1' else 'OFF'}) | "
                        f"5G='{s2_5.get('ssid')}' ({'ON' if s2_5.get('enable')=='1' else 'OFF'})"
                    )
            else:
                results.append(
                    {
                        "id": ep["id"],
                        "ip": ep["ip"],
                        "port": info["port"],
                        "status": "applied_rebooting",
                        "mode": mode,
                    }
                )

        mk_result = None
        if toggle_mk:
            if args.apply:
                mk_result = set_mikrotik_vlan20_mode(mode)
                if not args.json:
                    print(
                        f"[+] MikroTik RB750Gr3 -> Mode '{mode.upper()}': "
                        f"Hotspot={'ON' if mk_result['hotspot_enabled'] else 'OFF'} | "
                        f"Blokir Internet VLAN 20={'ON' if mk_result['internet_blocked'] else 'OFF'}"
                    )
            elif not args.json:
                if mode == "ujian":
                    print("[*] (Dry-Run) MikroTik RB750Gr3: akan mematikan Hotspot (hs-smknuda) & mengaktifkan Blokir Internet VLAN 20.")
                else:
                    print("[*] (Dry-Run) MikroTik RB750Gr3: akan mematikan Blokir Internet VLAN 20 & mengaktifkan Hotspot (hs-smknuda).")

        if args.json:
            print(json.dumps({"mode": mode, "mikrotik": mk_result, "routers": results}, indent=2))


def resolve_ssid_password(args) -> str:
    """Ambil password SSID dari env, stdin, atau argumen CLI."""
    if getattr(args, "password_env", None):
        val = os.environ.get(args.password_env) or get_env(args.password_env, "")
        if not val:
            raise RuntimeError(f"Environment variable '{args.password_env}' kosong atau tidak ditemukan.")
        return val
    if getattr(args, "password_stdin", False):
        return sys.stdin.readline().rstrip("\r\n")
    return args.password


def cmd_ssid(args):
    with acquire_netctl_lock():
        eps = resolve_targets(args.targets)
        slot = args.slot
        pw_val = resolve_ssid_password(args)
        results = []
        for ep in eps:
            info = inspect_router(ep, check_wan=False)
            if not info.get("reachable"):
                results.append({"id": ep["id"], "ip": ep["ip"], "status": "offline"})
                if not args.json:
                    print(f"[-] {ep['id']} ({ep['ip']}) OFFLINE, dilewati.")
                continue
            en_val = True if args.enable == "on" else (False if args.enable == "off" else None)
            if not args.json:
                print(
                    f"[*] Custom SSID Slot {slot} pada {ep['id']} ({ep['ip']}:{info['port']}): "
                    f"name24={args.name24} name5={args.name5} enable={args.enable} pass={'(set)' if pw_val else '(unchanged)'}"
                )
            if not args.apply:
                results.append({"id": ep["id"], "ip": ep["ip"], "port": info["port"], "status": "dry_run", "slot": slot})
                if not args.json:
                    print("    (Dry-Run) Tambahkan --apply untuk menerapkan perubahan SSID.")
                continue
            c = GGCClient(ep["ip"], port=info["port"])
            c.login()
            try:
                if args.name24 is not None or en_val is not None or args.max_user is not None:
                    r24 = set_wlan_ssid_preserve_state(c, "2.4G", slot, ssid=args.name24, enable=en_val, max_user=args.max_user)
                    if not args.json:
                        print(f"    + 2.4G Slot {slot}: SSID='{r24['ssid']}' Enable={r24['enable']}")
                if args.name5 is not None or en_val is not None or args.max_user is not None:
                    r5 = set_wlan_ssid_preserve_state(c, "5G", slot, ssid=args.name5, enable=en_val, max_user=args.max_user)
                    if not args.json:
                        print(f"    + 5G   Slot {slot}: SSID='{r5['ssid']}' Enable={r5['enable']}")
                if pw_val is not None:
                    set_wlan_security(c, "2.4G", slot, pw_val)
                    set_wlan_security(c, "5G", slot, pw_val)
                    if not args.json:
                        print(f"    + Security Slot {slot} diatur ke {'OPEN' if pw_val.lower()=='open' else 'WPA2-PSK'}")
            finally:
                c.logout()

            after = inspect_router(ep, check_wan=False)
            s_key24 = f"ssid{slot}_24"
            s_key5 = f"ssid{slot}_5"
            results.append(
                {
                    "id": ep["id"],
                    "ip": ep["ip"],
                    "port": info["port"],
                    "status": "applied",
                    "slot": slot,
                    "after_24": after.get(s_key24),
                    "after_5": after.get(s_key5),
                }
            )
        if args.json:
            print(json.dumps(results, indent=2))


def parse_pondok_queue() -> dict:
    out = run_mikrotik_ssh('/queue simple print detail without-paging where name="4_PONDOK"')
    text = " ".join(line.strip() for line in out.splitlines())
    m_comment = re.search(r';;;\s*(.*?)\s+name="4_PONDOK"', text)
    m_limit_at = re.search(r'limit-at=([^\s]+)', text)
    m_max_limit = re.search(r'max-limit=([^\s]+)', text)
    m_burst = re.search(r'burst-limit=([^\s]+)', text)
    m_thresh = re.search(r'burst-threshold=([^\s]+)', text)
    m_btime = re.search(r'burst-time=([^\s]+)', text)
    return {
        "name": "4_PONDOK",
        "comment": m_comment.group(1).strip() if m_comment else "",
        "limit_at": m_limit_at.group(1) if m_limit_at else "",
        "max_limit": m_max_limit.group(1) if m_max_limit else "",
        "burst_limit": m_burst.group(1) if m_burst else "",
        "burst_threshold": m_thresh.group(1) if m_thresh else "",
        "burst_time": m_btime.group(1) if m_btime else "",
    }


def cmd_pondok(args):
    with acquire_netctl_lock():
        cur = parse_pondok_queue()
        preset = args.preset.lower()
        if preset == "status":
            if args.json:
                print(json.dumps({"status": "ok", "queue": cur}, indent=2))
            else:
                print(f"[STATUS 4_PONDOK] max-limit={cur['max_limit']} limit-at={cur['limit_at']} burst={cur['burst_limit']}")
                print(f"                  comment=\"{cur['comment']}\"")
            return

        if preset == "kbm":
            cfg = {
                "limit_at": "15M/15M",
                "max_limit": "30M/30M",
                "burst_limit": "45M/45M",
                "burst_threshold": "25M/25M",
                "burst_time": "20s/20s",
                "comment": "Prioritas 6: Jalur HTB Pondok [MODE JAM SEKOLAH 06:30-12:30: 30M/30M + Burst 45M]",
            }
        elif preset == "normal":
            cfg = {
                "limit_at": "20M/25M",
                "max_limit": "90M/95M",
                "burst_limit": "0/0",
                "burst_threshold": "0/0",
                "burst_time": "0s/0s",
                "comment": "Prioritas 6: Jalur HTB Pondok [MODE NORMAL 12:30-06:30: 90M/95M Longgar + fq-codel]",
            }
        elif preset == "custom":
            if not args.max_limit:
                raise RuntimeError("Mode 'pondok custom' wajib menyertakan --max-limit (misal: --max-limit 50M/50M).")
            rate_re = re.compile(r"^\d+[kKmMgG]?/\d+[kKmMgG]?$")
            btime_re = re.compile(r"^\d+s?/\d+s?$")
            cfg = {
                "limit_at": args.limit_at or "20M/20M",
                "max_limit": args.max_limit,
                "burst_limit": args.burst_limit or "0/0",
                "burst_threshold": args.burst_threshold or "0/0",
                "burst_time": args.burst_time or "0s/0s",
                "comment": f"Prioritas 6: Jalur HTB Pondok [MODE CUSTOM: {args.max_limit}]",
            }
            for k in ("limit_at", "max_limit", "burst_limit", "burst_threshold"):
                if not rate_re.match(str(cfg[k])):
                    raise ValueError(f"Format {k} tidak valid (gunakan format UL/DL seperti 50M/50M): {cfg[k]}")
            if not btime_re.match(str(cfg["burst_time"])):
                raise ValueError(f"Format burst_time tidak valid (gunakan format seperti 20s/20s): {cfg['burst_time']}")
        else:
            raise RuntimeError(f"Preset pondok tidak dikenal: {preset}")

        if not args.apply:
            if args.json:
                print(json.dumps({"status": "dry_run", "preset": preset, "current": cur, "target": cfg}, indent=2))
            else:
                print(f"[*] Queue 4_PONDOK saat ini : max-limit={cur['max_limit']} burst={cur['burst_limit']}")
                print(f"[*] Target preset '{preset.upper()}' : max-limit={cfg['max_limit']} limit-at={cfg['limit_at']} burst={cfg['burst_limit']}")
                print("    (Dry-Run) Tambahkan --apply untuk menerapkan ke MikroTik RB750Gr3.")
            return

        ros_cmd = (
            f'/queue simple set [find name="4_PONDOK"] '
            f'limit-at={cfg["limit_at"]} max-limit={cfg["max_limit"]} '
            f'burst-limit={cfg["burst_limit"]} burst-threshold={cfg["burst_threshold"]} '
            f'burst-time={cfg["burst_time"]} comment="{cfg["comment"]}"'
        )
        run_mikrotik_ssh(ros_cmd)
        after = parse_pondok_queue()
        record_audit("netctl", f"pondok_{preset}", "4_PONDOK", "applied", f"Max-limit diubah ke {after['max_limit']}")
        if args.json:
            print(json.dumps({"status": "applied", "preset": preset, "before": cur, "after": after}, indent=2))
        else:
            print(f"[+] Queue 4_PONDOK berhasil diubah ke preset '{preset.upper()}':")
            print(f"    [Verifikasi Baca-Ulang] max-limit={after['max_limit']} limit-at={after['limit_at']} burst={after['burst_limit']}")
            print(f"                            comment=\"{after['comment']}\"")


def cmd_telemetry(args):
    action = args.action.lower()
    if action == "snapshot":
        snap = take_telemetry_snapshot(run_mikrotik_ssh, get_onu_status)
        if args.json:
            print(json.dumps(snap, indent=2))
        else:
            mk = snap["mikrotik"]
            olt = snap["olt"]
            print(
                f"[SNAPSHOT {snap['ts']}] CPU:{mk['cpu_load']}% | FreeMem:{mk['free_mem_mb']}MB | "
                f"Hotspot:{mk['hotspot_active']} | PPPoE:{mk['pppoe_active']} | "
                f"DHCP(bound/wait):{mk['dhcp_bound']}/{mk['dhcp_waiting']} | "
                f"OLT:{olt['online']}/{olt['total']} | DroppedPkts:{mk['total_dropped_pkts']}"
            )
    elif action == "report":
        rep = get_analytics_report(hours=args.hours, limit_events=args.limit)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            print("==========================================================================================")
            print(f"           LAPORAN ANALITIK & LOG EKSPERIMEN ({rep['window_hours']} JAM TERAKHIR | DB: {rep['db_size_kb']} KB)           ")
            print("==========================================================================================")
            print(f" Ringkasan Kategori Log : {json.dumps(rep['category_counts'])}")
            if rep["experiments"]:
                print("------------------------------------------------------------------------------------------")
                print(" Sesi Eksperimen Terakhir:")
                for ex in rep["experiments"][:5]:
                    m = ex.get("metrics", {})
                    st_lbl = "AKTIF" if not ex["end_ts"] else f"Selesai ({ex['end_ts']})"
                    print(
                        f"  #{ex['id']} [{st_lbl}] {ex['name']} (Mode:{ex['mode_preset'] or '-'}) | "
                        f"Durasi:{m.get('duration_min')}m | PeakHS:{m.get('peak_hotspot')} | "
                        f"DeltaDrop:{m.get('delta_dropped_pkts')} pkt | Anomali:{m.get('anomalies_count')}"
                    )
            if rep["events"]:
                print("------------------------------------------------------------------------------------------")
                print(" Log Diagnosa & Anomali Terbaru:")
                for ev in rep["events"][:15]:
                    rep_str = f" (x{ev['repeat_count']})" if ev["repeat_count"] > 1 else ""
                    print(f"  [{ev['ts']}] [{ev['category']:<14}] {ev['message']}{rep_str}")
            print("==========================================================================================")
    elif action == "setup-syslog":
        res = setup_mikrotik_syslog(run_mikrotik_ssh, target_ip=args.syslog_ip, target_port=args.syslog_port, apply=args.apply)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[SYSLOG SETUP -> {res['target']}] Status: {res['status']}")
            print(res.get("verified_config") or res.get("current_config") or "")
            if res.get("note"):
                print(f"  {res['note']}")
    elif action == "prune":
        res = prune_old_records(days=args.days)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[PRUNE >{res['retention_days']}d] Dihapus: {res['deleted_syslog']} syslog, {res['deleted_snapshots']} snapshot.")
    elif action == "exp-start":
        if not args.name:
            raise RuntimeError("exp-start wajib menyertakan --name 'Nama Eksperimen'")
        snap = take_telemetry_snapshot(run_mikrotik_ssh, get_onu_status)
        cur_drops = snap["mikrotik"]["total_dropped_pkts"]
        res = start_experiment(args.name, mode_preset=args.mode_preset or "", targets=args.targets or "all", notes=args.notes or "", current_drops=cur_drops)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[+] Eksperimen #{res['id']} dimulai: '{res['name']}' pada {res['start_ts']}")
    elif action == "exp-stop":
        res = stop_experiment()
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[+] Eksperimen dihentikan: {json.dumps(res)}")


def main():
    ap = argparse.ArgumentParser(description="netctl — Mesin Operasi Fleksibel Jaringan SMK NU Darussalam")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_drift = sub.add_parser("drift", help="Cek status live dan deteksi selisih konfigurasi (Read-Only)")
    p_drift.add_argument("targets", nargs="*", help="Daftar ID router (misal: GGC-05 GGC-07) atau kosong untuk semua")
    p_drift.add_argument("--json", action="store_true")

    p_sync = sub.add_parser("sync", help="Standarkan SSID, Channel, MTU WAN1 (1492), dan comment /ppp secret MikroTik")
    p_sync.add_argument("targets", nargs="*", help="Daftar ID router atau 'all'")
    p_sync.add_argument("--apply", action="store_true", help="Eksekusi perubahan (tanpa ini hanya dry-run)")
    p_sync.add_argument("--json", action="store_true")

    p_mode = sub.add_parser("mode", help="Ubah mode operasi ruangan: harian (Hotspot VLAN 20) atau ujian (Bridge VLAN 20 CBT)")
    p_mode.add_argument("preset", choices=["harian", "ujian"])
    p_mode.add_argument("targets", nargs="*", help="Daftar ID router atau 'all'")
    p_mode.add_argument("--mikrotik", action="store_true", help="Ikut toggle Hotspot Server & Firewall VLAN 20 di RB750Gr3 (otomatis aktif jika target 'all')")
    p_mode.add_argument("--no-mikrotik", action="store_true", help="Jangan sentuh Hotspot Server / Firewall MikroTik saat ubah mode")
    p_mode.add_argument("--no-reboot", action="store_true", help="Jangan reboot router setelah ubah mode/SSID")
    p_mode.add_argument("--keep-hotspot", action="store_true", help="(Legacy) Tidak digunakan pada mode Bridge VLAN 20")
    p_mode.add_argument("--apply", action="store_true")
    p_mode.add_argument("--json", action="store_true")

    p_ssid = sub.add_parser("ssid", help="Ubah nama SSID, status ON/OFF, atau password secara fleksibel/custom")
    p_ssid.add_argument("--slot", type=int, choices=[1, 2, 3, 4], required=True, help="1=SSID1 (Ujian), 2=SSID2 (Hotspot)")
    p_ssid.add_argument("--name24", help="Nama SSID 2.4GHz baru")
    p_ssid.add_argument("--name5", help="Nama SSID 5GHz baru")
    p_ssid.add_argument("--enable", choices=["on", "off"], help="Nyalakan atau matikan SSID")
    p_ssid.add_argument("--password", help="Password WPA2 baru, atau ketik 'open' untuk tanpa password")
    p_ssid.add_argument("--password-env", help="Nama environment variable yang berisi password WPA2 (aman dari ps aux)")
    p_ssid.add_argument("--password-stdin", action="store_true", help="Baca password WPA2 dari standard input")
    p_ssid.add_argument("--max-user", type=int, help="Batas maksimal klien (1-32)")
    p_ssid.add_argument("--apply", action="store_true")
    p_ssid.add_argument("--json", action="store_true")
    p_ssid.add_argument("targets", nargs="*", help="Daftar ID router atau 'all'")

    p_pondok = sub.add_parser("pondok", help="Kontrol kebijakan bandwidth Queue 4_PONDOK di MikroTik RB750Gr3")
    p_pondok.add_argument("preset", choices=["status", "kbm", "normal", "custom"], help="status, kbm (30M), normal (90M/95M), atau custom")
    p_pondok.add_argument("--max-limit", help="Max-limit custom (misal: 50M/50M)")
    p_pondok.add_argument("--limit-at", help="Limit-at custom (misal: 20M/20M)")
    p_pondok.add_argument("--burst-limit", help="Burst-limit custom (misal: 0/0)")
    p_pondok.add_argument("--burst-threshold", help="Burst-threshold custom (misal: 0/0)")
    p_pondok.add_argument("--burst-time", help="Burst-time custom (misal: 0s/0s)")
    p_pondok.add_argument("--apply", action="store_true")
    p_pondok.add_argument("--json", action="store_true")

    p_tel = sub.add_parser("telemetry", help="Blackbox Recorder, Log Diagnosa, & Analitik Eksperimen (SQLite)")
    p_tel.add_argument(
        "action",
        choices=["snapshot", "report", "setup-syslog", "prune", "exp-start", "exp-stop"],
        help="snapshot, report, setup-syslog, prune, exp-start, atau exp-stop",
    )
    p_tel.add_argument("--hours", type=int, default=24, help="Rentang jam laporan (default 24)")
    p_tel.add_argument("--limit", type=int, default=50, help="Batas jumlah event log")
    p_tel.add_argument("--days", type=int, default=14, help="Retensi hari untuk prune (default 14)")
    p_tel.add_argument("--syslog-ip", default="10.10.11.74", help="IP penerima syslog UDP (default smknuda2 10.10.11.74)")
    p_tel.add_argument("--syslog-port", type=int, default=5140, help="Port UDP syslog (default 5140)")
    p_tel.add_argument("--name", help="Nama sesi eksperimen (untuk exp-start)")
    p_tel.add_argument("--mode-preset", help="Label mode eksperimen (misal: harian / ujian / custom)")
    p_tel.add_argument("--targets", default="all", help="Target router eksperimen")
    p_tel.add_argument("--notes", help="Catatan eksperimen")
    p_tel.add_argument("--apply", action="store_true")
    p_tel.add_argument("--json", action="store_true")

    args = ap.parse_args()
    if args.cmd == "drift":
        cmd_drift(args)
    elif args.cmd == "sync":
        cmd_sync(args)
    elif args.cmd == "mode":
        cmd_mode(args)
    elif args.cmd == "ssid":
        cmd_ssid(args)
    elif args.cmd == "pondok":
        cmd_pondok(args)
    elif args.cmd == "telemetry":
        cmd_telemetry(args)


if __name__ == "__main__":
    main()
