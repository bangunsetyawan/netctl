#!/usr/bin/env python3
import base64
import json
import re
import sys
import urllib.request
from config import get_env, load_inventory

HOST = get_env("OLT_HOST", "10.10.10.4")
USER = get_env("OLT_USER", "")
PASS = get_env("OLT_PASS", "")


def fetch_url(path):
    url = f"http://{HOST}/{path}"
    req = urllib.request.Request(url)
    auth = base64.b64encode(f"{USER}:{PASS}".encode()).decode()
    req.add_header("Authorization", f"Basic {auth}")
    last_err = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.read().decode(errors="replace")
        except Exception as e:
            last_err = e
            import time
            time.sleep(0.5)
    raise last_err


def get_system_info():
    html = fetch_url("system.asp")
    match = re.search(r"var sysInfo = new Array\((.*?)\);", html)
    if not match:
        return {"error": "Gagal parsing system info"}
    items = [x.strip().strip('"').strip("'") for x in match.group(1).split(",")]
    return {
        "device_model": items[3] if len(items) > 3 else "N/A",
        "device_name": items[1] if len(items) > 1 else "N/A",
        "firmware": f"{items[4]} {items[5]}" if len(items) > 5 else "N/A",
        "mac": items[6] if len(items) > 6 else "N/A",
        "uptime": items[9] if len(items) > 9 else "N/A",
        "cpu_load": f"{items[10]}%",
        "memory_load": f"{items[11]}%",
    }


def get_onu_status():
    html = fetch_url("onuAllPonOnuList.asp")
    lines = html.splitlines()
    in_table = False
    onus = []
    inv = load_inventory()
    pon_map = {}
    for ep in inv.get("endpoints_pppoe_and_lab", []):
        if ep.get("mac_pon_observed"):
            pon_map[ep["mac_pon_observed"].lower()] = ep["id"]

    for line in lines:
        if "var onutable=new Array(" in line:
            in_table = True
            continue
        if in_table:
            if ");" in line:
                break
            raw = line.strip().rstrip(",")
            if raw:
                parts = [p.strip().strip("'").strip('"') for p in raw.split(",")]
                if len(parts) >= 12:
                    mac_lower = parts[2].lower()
                    onus.append({
                        "port": parts[0],
                        "name": parts[1],
                        "mac": parts[2],
                        "status": parts[3],
                        "rx_power": f"{parts[11]} dBm" if parts[11] != "--" else "--",
                        "inventory_id": pon_map.get(mac_lower, "-"),
                    })
    return onus


if __name__ == "__main__":
    sys_data = get_system_info()
    onus = get_onu_status()
    if "--json" in sys.argv:
        print(json.dumps({"system": sys_data, "onus": onus}, indent=2))
        sys.exit(0)

    print("==========================================================================")
    print("                  TELEMETRI OLT HIOSO HA7302CST (10.10.10.4)              ")
    print("==========================================================================")
    for k, v in sys_data.items():
        print(f" {k.replace('_', ' ').capitalize():<15}: {v}")
    print("--------------------------------------------------------------------------")
    online_count = sum(1 for o in onus if o["status"].lower() == "up")
    print(f" Total ONU Terdaftar: {len(onus)} | Online: {online_count} | Offline: {len(onus) - online_count}")
    print("--------------------------------------------------------------------------")
    print(f" {'Port':<10} {'Status':<8} {'Rx Power':<12} {'Nama OLT':<16} {'Inv ID':<12} {'MAC PON'}")
    print("-" * 74)
    for o in onus:
        print(f" {o['port']:<10} {o['status']:<8} {o['rx_power']:<12} {o['name']:<16} {o['inventory_id']:<12} {o['mac']}")
    print("==========================================================================")
