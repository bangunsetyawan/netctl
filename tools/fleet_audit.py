#!/usr/bin/env python3
"""
Audit Read-Only menyeluruh untuk seluruh armada GGC-Link + OLT HIOSO.
Mencocokkan kondisi nyata (Live) dengan inventory/devices.json tanpa mengubah konfigurasi apa pun.
"""
import json
import socket
import sys
from config import load_inventory
from ggc_tool import GGCClient, parse_tm
from ggc_vlan20_helper import get_wan_details, get_wlan_info
from olt_telemetry import get_onu_status, get_system_info


def check_tcp(host: str, port: int, timeout: float = 1.2) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def audit_single_ggc(ep: dict) -> dict:
    host = ep["ip"]
    port = 8080 if check_tcp(host, 8080) else (80 if check_tcp(host, 80) else None)
    if not port:
        return {
            "id": ep["id"],
            "room": ep["room"],
            "ip": host,
            "reachable": False,
            "port": None,
        }
    c = GGCClient(host, port=port)
    try:
        c.login()
        w24 = parse_tm(c.get_page("net_11n_conf_t.gch"))
        w5 = parse_tm(c.get_page("net_11n_conf_t2.gch"))
        w1_24 = get_wlan_info(c, "2.4G", "IGD.LD1.WLAN1")
        w2_24 = get_wlan_info(c, "2.4G", "IGD.LD1.WLAN2")
        w1_5 = get_wlan_info(c, "5G", "IGD.LD1.WLAN5")
        w2_5 = get_wlan_info(c, "5G", "IGD.LD1.WLAN6")
        wans = get_wan_details(c)
        has_vlan20 = any(str(w.get("vlan")) == "20" and w.get("type") == "BRIDGE" for w in wans)
        return {
            "id": ep["id"],
            "room": ep["room"],
            "ip": host,
            "reachable": True,
            "port": port,
            "ch24": w24.get("Channel"),
            "ch5": w5.get("Channel"),
            "ssid1_24": f"{w1_24.get('ssid')} ({'ON' if w1_24.get('enable') == '1' else 'OFF'})",
            "ssid1_5": f"{w1_5.get('ssid')} ({'ON' if w1_5.get('enable') == '1' else 'OFF'})",
            "ssid2_24": f"{w2_24.get('ssid')} ({'ON' if w2_24.get('enable') == '1' else 'OFF'})",
            "ssid2_5": f"{w2_5.get('ssid')} ({'ON' if w2_5.get('enable') == '1' else 'OFF'})",
            "vlan20_bridge": has_vlan20,
            "wans": wans,
        }
    except Exception as e:
        return {
            "id": ep["id"],
            "room": ep["room"],
            "ip": host,
            "reachable": True,
            "port": port,
            "error": str(e),
        }
    finally:
        c.logout()


def main():
    inv = load_inventory()
    olt_sys = {}
    olt_onus = []
    try:
        olt_sys = get_system_info()
        olt_onus = get_onu_status()
    except Exception as e:
        olt_sys = {"error": str(e)}

    results = []
    for ep in inv.get("endpoints_pppoe_and_lab", []):
        if ep.get("type") != "ggclink":
            continue
        results.append(audit_single_ggc(ep))

    if "--json" in sys.argv:
        print(json.dumps({"olt_system": olt_sys, "olt_onus": olt_onus, "ggc_fleet": results}, indent=2))
        return

    print("==========================================================================================")
    print("                 LAPORAN AUDIT LIVE ARMADA ROUTER GGC-LINK & OLT HIOSO                    ")
    print("==========================================================================================")
    if olt_onus:
        up_onus = sum(1 for o in olt_onus if o["status"].lower() == "up")
        print(f" OLT HIOSO (10.10.10.4): {up_onus}/{len(olt_onus)} ONU Online | Uptime: {olt_sys.get('uptime', '-')}")
    print("------------------------------------------------------------------------------------------")
    print(f" {'ID':<12} {'IP:Port':<19} {'Ch(2.4/5)':<10} {'VLAN20':<7} {'SSID1 (Ujian)':<22} {'SSID2 (Hotspot)'}")
    print("-" * 90)
    for r in results:
        if not r.get("reachable"):
            print(f" {r['id']:<12} {r['ip']:<19} {'OFFLINE':<10} {'-':<7} {'-':<22} {'-'}")
            continue
        if r.get("error"):
            print(f" {r['id']:<12} {r['ip']}:{r['port']:<14} {'ERR':<10} {r['error']}")
            continue
        ip_port = f"{r['ip']}:{r['port']}"
        chs = f"{r['ch24']}/{r['ch5']}"
        v20 = "YES" if r["vlan20_bridge"] else "NO"
        print(f" {r['id']:<12} {ip_port:<19} {chs:<10} {v20:<7} {r['ssid1_24']:<22} {r['ssid2_24']}")
    print("==========================================================================================")


if __name__ == "__main__":
    main()
