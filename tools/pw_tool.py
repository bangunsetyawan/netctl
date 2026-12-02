#!/usr/bin/env python3
"""Helper audit, monitoring, & kontrol mode WLAN untuk ONT XP80DB (PW-01 & PW-02)."""
import argparse
import json
import re
import socket
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from config import get_env, load_inventory
from olt_telemetry import get_onu_status, get_system_info


def _split_csv(raw: str) -> list[str]:
    return [x.strip() for x in raw.split(",") if x.strip() != ""]


def _split_js_args(raw: str) -> list[str]:
    args = []
    for m in re.finditer(r'"([^"]*)"|\'([^\']*)\'|([^,\s]+)', raw):
        val = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
        args.append(val)
    return args


class XP80DBClient:
    """HTTP client berbasis socket mentah untuk Web UI XP80DB (tahan HTTP/0.9 & HTTP/1.0)."""

    def __init__(self, host: str, port: int = 80, user: str = None, password: str = None, timeout: float = 5.0):
        self.host = host
        self.port = int(port)
        self.user = user or get_env("PW_USER", "suplier")
        self.password = password or get_env("PW_PASS", "")
        self.timeout = timeout
        self.cookies: dict[str, str] = {"loginTimes": "0"}
        self.logged_in = False

    def _request(self, method: str, path: str, body: bytes = b"") -> str:
        hdrs = [
            f"{method} {path} HTTP/1.0",
            f"Host: {self.host}",
            f"Referer: http://{self.host}/cgi-bin/login.asp",
            "Connection: close",
        ]
        if self.cookies:
            hdrs.append("Cookie: " + "; ".join(f"{k}={v}" for k, v in self.cookies.items()))
        if body:
            hdrs.append("X-Requested-With: XMLHttpRequest")
            hdrs.append("Content-Type: application/x-www-form-urlencoded; charset=UTF-8")
            hdrs.append(f"Content-Length: {len(body)}")

        with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
            sock.settimeout(self.timeout)
            sock.sendall(("\r\n".join(hdrs) + "\r\n\r\n").encode("latin-1") + body)
            chunks = []
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)

        raw = b"".join(chunks)
        if raw.startswith(b"HTTP/") and b"\r\n\r\n" in raw:
            _, resp_body = raw.split(b"\r\n\r\n", 1)
        else:
            resp_body = raw
        return resp_body.decode("latin-1", errors="replace")

    def login(self) -> dict:
        if not self.password:
            raise RuntimeError("PW_PASS belum diisi di .env")
        payload = urllib.parse.urlencode({
            "frashnum": "",
            "action": "login",
            "Frm_Logintoken": "",
            "username": self.user,
            "password": self.password,
        }).encode("ascii")
        resp_text = self._request("POST", "/cgi-bin/check_auth.json", body=payload)
        try:
            data = json.loads(resp_text)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Respon login tidak valid dari {self.host}: {resp_text[:120]}") from exc

        if data.get("Locked") == "1":
            raise RuntimeError(f"Login {self.host} terkunci sementara (Locked=1)")
        if data.get("Logged") in ("1", "2"):
            raise RuntimeError(f"Akun Web UI {self.host} sedang dipakai sesi lain (Logged={data.get('Logged')})")
        if data.get("Privilege") not in ("1", "2"):
            raise RuntimeError(f"Kredensial Web UI {self.host} ditolak (Privilege={data.get('Privilege')})")

        token = data.get("ecntToken", "")
        if not token or token == "00000000000000000":
            raise RuntimeError(f"Token sesi kosong dari {self.host}")
        self.cookies["ecntToken"] = token
        self.logged_in = True
        return data

    def logout(self):
        if not self.logged_in:
            return
        try:
            self._request("GET", "/cgi-bin/logout.cgi")
        except OSError:
            pass
        finally:
            self.logged_in = False

    def get_page(self, path: str) -> str:
        return self._request("GET", path)

    def get_wan_status(self) -> list[dict]:
        """Parse daftar interface WAN dan status IP/PPPoE/VLAN20 dari sta-wan.asp."""
        html = self.get_page("/cgi-bin/sta-wan.asp")
        arrays = [m.group(1) for m in re.finditer(r'vArrayStr\s*=\s*"([^"]*)"', html)]
        if not arrays:
            return []
        names = _split_csv(arrays[0])
        # Urutan vArrayStr di sta-wan.asp XP80DB:
        # 0:WanName, 3:IfName, 6:Enable, 8:IPVersion, 9:Status4, 10:IP4, 11:ENCAP, 12:GW4, 25:VidPRI, 26:MAC
        def _at(idx: int) -> list[str]:
            return [x.strip() for x in arrays[idx].split(",")] if idx < len(arrays) else []

        statuses = _at(9)
        ips = _at(10)
        encaps = _at(11)
        gws = _at(12)
        vids = _at(25)
        macs = _at(26)

        wans = []
        for i, name in enumerate(names):
            vid_raw = vids[i] if i < len(vids) else ""
            vid = vid_raw.split("/")[0] if "/" in vid_raw else vid_raw
            if not vid or vid == "-":
                m_vid = re.search(r"_VID_(\d+)", name)
                vid = m_vid.group(1) if m_vid else ""
            is_bridge = "_B_" in name
            wans.append({
                "name": name,
                "mode": "BRIDGE" if is_bridge else (encaps[i] if i < len(encaps) and encaps[i] else "ROUTE"),
                "status": statuses[i] if i < len(statuses) else "-",
                "ip": ips[i] if i < len(ips) else "-",
                "gateway": gws[i] if i < len(gws) else "-",
                "vlan": vid if vid and vid != "-" else None,
                "mac": macs[i] if i < len(macs) else "-",
            })
        return wans

    def _get_wlan_band(self, path: str, start_idx: int) -> dict:
        html = self.get_page(path)
        m_en = re.search(r"setCheck\('wlEnbl',\s*(\d+)\)", html)
        m_wlan = re.search(r"var Wlan = new Array\(new stWlan\((.*?)\),null\);", html, re.S)
        m_ssid = re.search(r"var Ssid = new Array\((.*?)\);", html, re.S)

        active = _split_js_args(m_wlan.group(1)) if m_wlan else []
        ssids = _split_js_args(m_ssid.group(1)) if m_ssid else []
        return {
            "radio_enable": m_en.group(1) == "1" if m_en else None,
            "channel": active[4] if len(active) > 4 else "-",
            "active_ssid": active[2] if len(active) > 2 else "-",
            "active_ssid_enable": (active[1] == "1") if len(active) > 1 else None,
            "active_security": active[8] if len(active) > 8 else "-",
            "ssids": {f"SSID{start_idx + i}": s for i, s in enumerate(ssids)},
        }

    def get_wlan_summary(self) -> dict:
        """Ambil ringkasan WLAN 2.4G (SSID1-4), 5G (SSID5-8), dan detail sta-user.asp."""
        b24 = self._get_wlan_band("/cgi-bin/net-wlan.asp", 1)
        b5 = self._get_wlan_band("/cgi-bin/net-wlan11ac.asp", 5)

        user_html = self.get_page("/cgi-bin/sta-user.asp")
        detail_24 = []
        for m in re.finditer(r"WlanInfo\[\d+\]\s*=\s*new stWlan\((.*?)\);", user_html):
            args = _split_js_args(m.group(1))
            if len(args) >= 4:
                detail_24.append({"ssid": args[2], "security": args[3]})

        detail_5 = []
        for m in re.finditer(r"WlanacInfo\[\d+\]\s*=\s*new stWlan\((.*?)\);", user_html):
            args = _split_js_args(m.group(1))
            if len(args) >= 4:
                detail_5.append({"ssid": args[2], "security": args[3]})

        return {
            "2.4G": b24,
            "5G": b5,
            "sta_24": detail_24,
            "sta_5": detail_5,
        }

    def get_dhcp_status(self) -> dict:
        html = self.get_page("/cgi-bin/net-dhcp.asp")
        m_srv = re.search(
            r'name="dhcpSrvType"[^>]*value="(\d+)"[^>]*checked|value="(\d+)"[^>]*name="dhcpSrvType"[^>]*checked',
            html,
            re.I,
        )
        mode_code = (m_srv.group(1) or m_srv.group(2)) if m_srv else None
        mode_map = {"0": "OFF", "1": "ON", "2": "RELAY"}
        m_start = re.search(r'name="dhcpEthStart"\s+value="([^"]*)"', html)
        m_end = re.search(r'name="dhcpEthEnd"\s+value="([^"]*)"', html)
        return {
            "mode_code": mode_code,
            "status": mode_map.get(mode_code, "UNKNOWN"),
            "start_ip": m_start.group(1) if m_start else "-",
            "end_ip": m_end.group(1) if m_end else "-",
        }

    def get_pon_status(self) -> dict:
        html = self.get_page("/cgi-bin/sta-pon.asp")
        state = "-"
        for m in re.finditer(r"this\.PonState\s*=\s*'([^']+)'", html):
            state = m.group(1)
        return {"pon_state": state}

    def _parse_config_form(self, html: str) -> dict[str, str]:
        m = re.search(r"<FORM name=ConfigForm.*?<\/FORM>", html, re.S | re.I)
        form_html = m.group(0) if m else html
        fields: dict[str, str] = {}
        for tag in re.findall(r"<input\b[^>]*>", form_html, re.I):
            m_name = re.search(r'name=["\']?([A-Za-z0-9_]+)["\']?', tag, re.I)
            if not m_name:
                continue
            name = m_name.group(1)
            m_type = re.search(r'type=["\']?([A-Za-z0-9_]+)["\']?', tag, re.I)
            itype = (m_type.group(1) if m_type else "text").lower()
            if itype in ("button", "submit", "reset"):
                continue
            if itype in ("checkbox", "radio") and not re.search(r"\bchecked\b", tag, re.I):
                continue
            m_val = re.search(r'value=["\']([^"\']*)["\']', tag, re.I)
            if not m_val:
                m_val = re.search(r'value=([^\s>]+)', tag, re.I)
            fields[name] = m_val.group(1) if m_val else ""
        return fields

    def set_wlan_slot(
        self,
        band: str,
        slot_idx: int,
        ssid: str = None,
        enable: bool = None,
        password: str = None,
        channel: str = None,
    ) -> dict:
        """
        Ubah SSID / status / security / channel pada XP80DB.
        band: '2.4G' (/cgi-bin/net-wlan.asp) atau '5G' (/cgi-bin/net-wlan11ac.asp)
        slot_idx: 0 (SSID1/SSID5 PPPoE) atau 1 (SSID2/SSID6 Bridge VLAN 20)
        """
        path = "/cgi-bin/net-wlan.asp" if band == "2.4G" else "/cgi-bin/net-wlan11ac.asp"
        html = self.get_page(path)

        # Pindah ke slot target dulu (selChangedSSID) agar form terisi nilai slot tsb
        switch_payload = urllib.parse.urlencode(
            {
                "wlSsidIdx": str(slot_idx),
                "SSID_Flag": "1",
                "Save_Flag": "0",
            }
        ).encode("utf-8")
        html = self._request("POST", path, body=switch_payload)

        m_wlan = re.search(r"var Wlan = new Array\(new stWlan\((.*?)\),null\);", html, re.S)
        active = _split_js_args(m_wlan.group(1)) if m_wlan else []

        cur_en = (active[1] == "1") if len(active) > 1 else True
        cur_ssid = active[2] if len(active) > 2 else ""
        cur_ch = active[4] if len(active) > 4 else "0"
        cur_hide = active[5] if len(active) > 5 else "0"
        cur_sec = active[8] if len(active) > 8 else "None"
        cur_psk = active[11] if len(active) > 11 else ""

        payload = self._parse_config_form(html)
        if band == "2.4G":
            payload["SMTWeb"] = "V_wlan_1"
            payload["TMS_init"] = "V_wlan_1"
            payload["hwlgMode"] = "9"  # b,g,n
            payload["wlgMode"] = "b,g,n"
            payload["wlTxPwr"] = "1"
            payload["wlRate"] = "Auto"
            payload["bwControl"] = "0"  # 20 MHz
            payload["giControl"] = "1"
            payload["wlMcs"] = "33"
            payload["bssCoex"] = "0"
            payload["wlAssociateNum"] = payload.get("wlAssociateNum") or "32"
        else:
            payload["hwlgMode"] = "14"  # ac,a,n
            payload["wlgMode"] = "ac,a,n"
            payload["wlTxPwr"] = "1"
            payload["pwlTxPwr"] = "1"
            payload["wlRate"] = "Auto"
            payload["bwControl"] = "1"  # 20/40 MHz
            payload["VhtbwControl"] = "0"
            payload["giControl"] = "1"
            payload["wlMcs"] = "33"
            payload["bssCoex"] = "0"

        payload["wlSsidIdx"] = str(slot_idx)
        payload["SSID_Flag"] = "0"
        payload["Save_Flag"] = "1"
        payload["hwlEnbl"] = "1"
        payload["wlEnbl"] = "1"

        target_en = cur_en if enable is None else enable
        payload["henableSsid"] = "1" if target_en else "0"
        if target_en:
            payload["enableSsid"] = "1"
        else:
            payload.pop("enableSsid", None)

        payload["wlSsid"] = cur_ssid if ssid is None else ssid
        payload["wlChannel"] = str(channel) if channel is not None else cur_ch
        payload["hwlHide"] = "1" if cur_hide == "1" else "0"
        if cur_hide != "1":
            payload.pop("wlHide", None)

        if password is not None:
            if not password or password.lower() == "open":
                payload["wlSecurMode"] = "None"
                payload["hwlAuthMode"] = "OPEN"
            else:
                payload["wlSecurMode"] = "11i"
                payload["hwlAuthMode"] = "WPA2PSK"
                payload["wlWpa"] = "AES"
                payload["wlWpaPsk"] = password
                payload["wlWpaGtkRekey"] = "3600"
        else:
            payload["wlSecurMode"] = cur_sec
            auth_map = {"None": "OPEN", "WPA": "WPAPSK", "11i": "WPA2PSK", "WPAand11i": "WPAPSKWPA2PSK"}
            payload["hwlAuthMode"] = auth_map.get(cur_sec, "OPEN")
            if cur_psk:
                payload["wlWpaPsk"] = cur_psk

        encoded = urllib.parse.urlencode(payload).encode("utf-8")
        self._request("POST", path, body=encoded)
        return {
            "band": band,
            "slot_idx": slot_idx,
            "ssid": payload["wlSsid"],
            "enable": target_en,
            "channel": payload["wlChannel"],
            "auth": payload["hwlAuthMode"],
        }

    def reboot(self):
        """Kirim perintah reboot bersih ke XP80DB (/cgi-bin/mag-reset.asp)."""
        payload = urllib.parse.urlencode(
            {
                "SMT": "V_reboot",
                "rebootflag": "1",
                "restoreFlag": "1",
            }
        ).encode("ascii")
        try:
            self._request("POST", "/cgi-bin/mag-reset.asp", body=payload)
        except OSError:
            pass


def run_mikrotik_ssh(cmd_str: str, timeout: int = 10) -> str:
    host = get_env("MIKROTIK_HOST", "10.10.10.1")
    user = get_env("MIKROTIK_USER", "admin")
    port = get_env("MIKROTIK_SSH_PORT", "22")
    res = subprocess.run(
        ["ssh", "-p", str(port), "-o", "BatchMode=yes", "-o", f"ConnectTimeout={timeout}", f"{user}@{host}", cmd_str],
        capture_output=True,
        text=True,
        timeout=timeout + 2,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"SSH exit {res.returncode}")
    return res.stdout


def get_mikrotik_pw_ppp() -> dict:
    """Ambil status /ppp/active dan /ppp/secret untuk seluruh target PW-*."""
    out = run_mikrotik_ssh(
        '/ppp/active/print terse without-paging where name~"^PW-"; '
        '/ppp/secret/print terse without-paging where name~"^PW-"'
    )
    active = {}
    secrets = {}
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        m_name = re.search(r"\bname=(\S+)", line)
        if not m_name:
            continue
        name = m_name.group(1)
        if "uptime=" in line:
            active[name] = {
                "address": (re.search(r"\baddress=(\S+)", line) or [None, "-"])[1],
                "caller_id": (re.search(r"\bcaller-id=(\S+)", line) or [None, "-"])[1],
                "uptime": (re.search(r"\buptime=(\S+)", line) or [None, "-"])[1],
            }
        elif "profile=" in line:
            secrets[name] = {
                "profile": (re.search(r"\bprofile=(\S+)", line) or [None, "-"])[1],
                "remote_address": (re.search(r"\bremote-address=(\S+)", line) or [None, "-"])[1],
            }
    return {"active": active, "secrets": secrets}


def ping_host(ip: str, count: int = 2) -> dict:
    res = subprocess.run(
        ["ping", "-c", str(count), "-W", "2", ip],
        capture_output=True,
        text=True,
        timeout=count * 3 + 2,
    )
    loss_m = re.search(r"(\d+(?:\.\d+)?)% packet loss", res.stdout)
    rtt_m = re.search(r"min/avg/max(?:/mdev)?\s*=\s*[\d.]+/([\d.]+)/", res.stdout)
    return {
        "ok": res.returncode == 0,
        "loss_pct": float(loss_m.group(1)) if loss_m else 100.0,
        "avg_ms": float(rtt_m.group(1)) if rtt_m else None,
    }


def check_tcp(host: str, port: int = 80, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def resolve_pw_targets(names: list[str]) -> list[dict]:
    inv = load_inventory()
    pw_list = [ep for ep in inv.get("endpoints_pppoe_and_lab", []) if ep.get("type") == "xp80db"]
    if not names or "all" in [n.lower() for n in names]:
        return pw_list
    wanted = {n.upper() for n in names}
    selected = [ep for ep in pw_list if ep["id"].upper() in wanted]
    if not selected:
        raise SystemExit(f"Target XP80DB tidak ditemukan di inventory: {', '.join(names)}")
    return selected


def inspect_pw_device(ep: dict, mk_ppp: dict, olt_onus: list[dict]) -> dict:
    dev_id = ep["id"]
    ip = ep["ip"]
    mac_pon = (ep.get("mac_pon_observed") or "").lower()
    olt_matches = [o for o in olt_onus if o.get("mac", "").lower() == mac_pon] if mac_pon else []

    ping_res = ping_host(ip)
    web_up = check_tcp(ip, ep.get("web_port_observed", 80))

    web_data = {}
    web_err = None
    if web_up:
        client = XP80DBClient(ip, port=ep.get("web_port_observed", 80))
        try:
            client.login()
            wans = client.get_wan_status()
            wlan = client.get_wlan_summary()
            dhcp = client.get_dhcp_status()
            pon = client.get_pon_status()
            web_data = {
                "pon": pon,
                "wans": wans,
                "has_vlan20_bridge": any(w.get("mode") == "BRIDGE" and str(w.get("vlan")) == "20" for w in wans),
                "wlan": wlan,
                "dhcp": dhcp,
            }
        except Exception as exc:
            web_err = str(exc)
        finally:
            client.logout()

    return {
        "id": dev_id,
        "ip": ip,
        "model": ep.get("model", "XP80DB"),
        "ping": ping_res,
        "pppoe_active": mk_ppp.get("active", {}).get(dev_id),
        "pppoe_secret": mk_ppp.get("secrets", {}).get(dev_id),
        "olt_entries": olt_matches,
        "web_reachable": web_up,
        "web_error": web_err,
        "web": web_data,
    }


def print_report(results: list[dict], olt_sys: dict, olt_onus: list[dict]):
    print("=" * 108)
    print("                    STATUS & AUDIT ONT XP80DB (PW-01 & PW-02) + OLT + MIKROTIK")
    print("=" * 108)
    if olt_onus:
        up_cnt = sum(1 for o in olt_onus if o.get("status", "").lower() == "up")
        print(f" OLT HIOSO: {up_cnt}/{len(olt_onus)} ONU Online | Uptime: {olt_sys.get('uptime', '-')}")
    elif olt_sys.get("error"):
        print(f" OLT HIOSO: ERROR ({olt_sys['error']})")
    print("-" * 108)

    for r in results:
        ppp = r["pppoe_active"]
        sec = r["pppoe_secret"] or {}
        ppp_str = f"UP {ppp['address']} ({ppp['uptime']}, MAC {ppp['caller_id']})" if ppp else "DOWN"
        ping_avg = f"{r['ping']['avg_ms']:.1f}ms" if r["ping"]["avg_ms"] is not None else "-"
        ping_str = f"{'OK' if r['ping']['ok'] else 'FAIL'} (loss {r['ping']['loss_pct']:.0f}%, avg {ping_avg})"

        olt_parts = [f"{o['port']}:{o['status']}({o['rx_power']})" for o in r["olt_entries"]]
        olt_str = ", ".join(olt_parts) if olt_parts else "-"
        stale_note = " [DUPLIKAT MAC OLT]" if len(r["olt_entries"]) > 1 else ""

        print(f" [{r['id']}] {r['ip']} | Profile: {sec.get('profile', '-')} | Ping: {ping_str}")
        print(f"   PPPoE : {ppp_str}")
        print(f"   OLT   : {olt_str}{stale_note}")

        if not r["web_reachable"]:
            print("   WebUI : OFFLINE (port 80 tidak merespon)")
        elif r["web_error"]:
            print(f"   WebUI : ERROR ({r['web_error']})")
        else:
            w = r["web"]
            wan_desc = ", ".join(
                f"{x['name']}({x['mode']}:{x['status']}" + (f" VLAN{x['vlan']}" if x.get("vlan") else "") + ")"
                for x in w["wans"]
            ) or "-"
            v20_str = "YES" if w["has_vlan20_bridge"] else "NO"
            dhcp = w["dhcp"]
            b24 = w["wlan"]["2.4G"]
            b5 = w["wlan"]["5G"]
            print(f"   WAN   : {wan_desc} | VLAN20 Bridge: {v20_str}")
            print(f"   DHCP  : {dhcp['status']} ({dhcp['start_ip']}..{dhcp['end_ip']})")
            print(
                f"   WLAN24: Radio={'ON' if b24['radio_enable'] else 'OFF'} Ch={b24['channel']} | "
                f"SSID1={b24['ssids'].get('SSID1', '-')} | SSID2={b24['ssids'].get('SSID2', '-')}"
            )
            print(
                f"   WLAN5G: Radio={'ON' if b5['radio_enable'] else 'OFF'} Ch={b5['channel']} | "
                f"SSID5={b5['ssids'].get('SSID5', '-')} | SSID6={b5['ssids'].get('SSID6', '-')}"
            )
        print("-" * 108)


def cmd_mode(args):
    mode = args.preset.lower()
    targets = resolve_pw_targets(args.targets)
    results = []
    for ep in targets:
        ip = ep.get("ip")
        port = int(ep.get("web_port_observed") or 80)
        ujian_ssid = ep.get("ujian_ssid") or f"CBT_{ep['id']}"
        ujian_pass = ep.get("ujian_password") or "open"
        hs_24, hs_5 = ep.get("expected_ssid2", ["smknuda@net", "smknuda@net_5G"])
        ch24 = ep.get("target_ch24")
        ch5 = ep.get("target_ch5")

        if not check_tcp(ip, port):
            results.append({"id": ep["id"], "ip": ip, "status": "offline"})
            if not args.json:
                print(f"[-] {ep['id']} ({ip}:{port}) OFFLINE, dilewati.")
            continue

        if not args.json:
            if mode == "ujian":
                print(
                    f"[*] Target {ep['id']} ({ip}:{port}) -> Mode 'UJIAN' (Bridge VLAN 20) | "
                    f"SSID2/6='{ujian_ssid}' (WPA2) | SSID1/5=OFF | Ch={ch24 or '-'}/{ch5 or '-'}"
                )
            else:
                print(
                    f"[*] Target {ep['id']} ({ip}:{port}) -> Mode 'HARIAN' (Hotspot VLAN 20) | "
                    f"SSID2/6='{hs_24}'/'{hs_5}' (OPEN) | SSID1/5=OFF | Ch={ch24 or '-'}/{ch5 or '-'}"
                )

        if not args.apply:
            results.append(
                {
                    "id": ep["id"],
                    "ip": ip,
                    "status": "dry_run",
                    "target_mode": mode,
                    "target_ssid2_24": ujian_ssid if mode == "ujian" else hs_24,
                    "target_ssid2_5": ujian_ssid if mode == "ujian" else hs_5,
                    "target_ch24": ch24,
                    "target_ch5": ch5,
                }
            )
            if not args.json:
                print("    (Dry-Run) Tambahkan --apply untuk menerapkan perubahan mode.")
            continue

        client = XP80DBClient(ip, port=port)
        client.login()
        try:
            # Slot 0 (SSID1/SSID5 PPPoE) selalu OFF
            r1_24 = client.set_wlan_slot("2.4G", 0, enable=False)
            r1_5 = client.set_wlan_slot("5G", 0, enable=False)
            if mode == "ujian":
                r2_24 = client.set_wlan_slot("2.4G", 1, ssid=ujian_ssid, enable=True, password=ujian_pass, channel=ch24)
                r2_5 = client.set_wlan_slot("5G", 1, ssid=ujian_ssid, enable=True, password=ujian_pass, channel=ch5)
            else:
                r2_24 = client.set_wlan_slot("2.4G", 1, ssid=hs_24, enable=True, password="open", channel=ch24)
                r2_5 = client.set_wlan_slot("5G", 1, ssid=hs_5, enable=True, password="open", channel=ch5)
            if not args.no_reboot:
                time.sleep(1.5)
                client.reboot()
                after = None
                if not args.json:
                    print(f"    + {ep['id']}: Perintah REBOOT dikirim (agar modul Wi-Fi/WPA2 fresh).")
            else:
                time.sleep(2.5)
                after = client.get_wlan_summary()
        finally:
            try:
                client.logout()
            except Exception:
                pass

        results.append(
            {
                "id": ep["id"],
                "ip": ip,
                "status": "applied_rebooting" if not args.no_reboot else "applied",
                "mode": mode,
                "applied": {"slot0_24": r1_24, "slot0_5": r1_5, "slot1_24": r2_24, "slot1_5": r2_5},
                "after_wlan": after,
            }
        )
        if not args.json and after is not None:
            b24 = after["2.4G"]
            b5 = after["5G"]
            print(
                f"    [Verifikasi Baca-Ulang] {ep['id']}: "
                f"2.4G Ch={b24['channel']} SSID2='{b24['ssids'].get('SSID2', '-')}' | "
                f"5G Ch={b5['channel']} SSID6='{b5['ssids'].get('SSID6', '-')}'"
            )

    if args.json:
        print(json.dumps(results, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Monitoring, audit, & kontrol mode XP80DB (PW-01 & PW-02)")
    sub = parser.add_subparsers(dest="cmd")

    for name in ("status", "audit"):
        p = sub.add_parser(name, help=f"Cek status live PW-01/PW-02 ({name})")
        p.add_argument("targets", nargs="*", default=["all"], help="Target ID (PW-01, PW-02, atau all)")
        p.add_argument("--json", action="store_true", help="Keluaran format JSON")

    p_mode = sub.add_parser("mode", help="Ubah mode operasi XP80DB: harian (Hotspot VLAN 20) atau ujian (Bridge VLAN 20 CBT)")
    p_mode.add_argument("preset", choices=["harian", "ujian"])
    p_mode.add_argument("targets", nargs="*", default=["PW-01"], help="Target ID (default: PW-01)")
    p_mode.add_argument("--no-reboot", action="store_true", help="Jangan reboot XP80DB setelah ubah mode/SSID")
    p_mode.add_argument("--apply", action="store_true", help="Eksekusi perubahan (tanpa ini hanya dry-run)")
    p_mode.add_argument("--json", action="store_true", help="Keluaran format JSON")

    args = parser.parse_args()
    if not args.cmd:
        args.cmd = "status"
        args.targets = ["all"]
        args.json = False

    if args.cmd == "mode":
        cmd_mode(args)
        return

    targets = resolve_pw_targets(args.targets)

    olt_sys, olt_onus = {}, []
    try:
        olt_sys = get_system_info()
        olt_onus = get_onu_status()
    except Exception as exc:
        olt_sys = {"error": str(exc)}

    try:
        mk_ppp = get_mikrotik_pw_ppp()
    except Exception as exc:
        mk_ppp = {"active": {}, "secrets": {}, "error": str(exc)}

    results = [inspect_pw_device(ep, mk_ppp, olt_onus) for ep in targets]
    if args.json:
        print(json.dumps({"olt": olt_sys, "devices": results}, indent=2))
        return
    print_report(results, olt_sys, olt_onus)


if __name__ == "__main__":
    main()
