#!/usr/bin/env python3
"""Helper audit & konfigurasi aman untuk router GGC-Link G680L-XPON (ZTE OEM)."""
import argparse
import http.cookiejar
import re
import sys
import time
import urllib.parse
import urllib.request
from config import detect_web_port, get_env


def decode_zte(s: str) -> str:
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)


def parse_tm(html: str) -> dict:
    d = {}
    for k, v in re.findall(r"Transfer_meaning\('([^']+)','([^']*)'\)", html):
        v = decode_zte(v)
        if k not in d or (not d[k] and v):
            d[k] = v
    return d


def parse_js_array(html: str, name: str) -> list:
    m = re.search(rf"var\s+{re.escape(name)}\s*=\s*new Array\(([^)]+)\)", html, re.S)
    if not m:
        return []
    return re.findall(r'"([^"]+)"', m.group(1))


def parse_form_fields(html: str) -> dict:
    fm = re.search(r"<form[^>]*name=(?:['\"]fSubmit['\"]|fSubmit)[^>]*>.*?</form>", html, re.I | re.S)
    if not fm:
        return {}
    tm = parse_tm(html)
    fields = {}
    for tag in re.findall(r"<input[^>]+>", fm.group(0), re.I):
        nm = re.search(r"""name=(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", tag, re.I)
        if not nm:
            continue
        name = nm.group(1) or nm.group(2) or nm.group(3)
        vm = re.search(r"""value=(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", tag, re.I)
        val = (vm.group(1) or vm.group(2) or vm.group(3)) if vm else ""
        if name in tm:
            val = tm[name]
        fields[name] = val
    return fields


def get_session_token(html: str) -> str:
    m = re.search(r'session_token\s*=\s*"([^"]+)"', html)
    return m.group(1) if m else ""


class GGCClient:
    def __init__(self, host: str, port: int = None, user: str = None, password: str = None):
        self.host = host
        self.port = int(port) if port else detect_web_port(host)
        self.base = f"http://{host}:{self.port}"
        self.user = user or get_env("GGC_USER", "")
        self.password = password or get_env("GGC_PASS", "")
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))

    def login(self):
        h0 = self.opener.open(self.base + "/", timeout=5).read().decode(errors="replace")
        m = re.search(r'Frm_Logintoken"\)\.value\s*=\s*"([^"]+)"', h0)
        tok = m.group(1) if m else ""
        data = urllib.parse.urlencode({
            "action": "login",
            "username": self.user,
            "Password": self.password,
            "Frm_Logintoken": tok,
            "frashnum": "",
        }).encode()
        resp = self.opener.open(self.base + "/", data=data, timeout=5).read().decode(errors="replace")
        if "top.gch" not in resp and "template.gch" not in resp and "Frm_Logintoken" in resp:
            raise RuntimeError("Login gagal ke " + self.base)

    def logout(self):
        try:
            self.opener.open(self.base + "/top.gch", data=b"logout=1", timeout=3).read()
        except Exception:
            pass

    def get_page(self, page: str) -> str:
        url = f"{self.base}/getpage.gch?pid=1002&nextpage={page}"
        return self.opener.open(url, timeout=6).read().decode(errors="replace")

    def post_page(self, page: str, payload: dict, timeout: int = 8) -> str:
        url = f"{self.base}/getpage.gch?pid=1002&nextpage={page}"
        data = urllib.parse.urlencode(payload).encode()
        return self.opener.open(url, data=data, timeout=timeout).read().decode(errors="replace")

    def audit(self) -> dict:
        dhcp = parse_tm(self.get_page("net_dhcp_dynamic_t.gch"))
        w24 = parse_tm(self.get_page("net_11n_conf_t.gch"))
        w5 = parse_tm(self.get_page("net_11n_conf_t2.gch"))
        s24 = parse_tm(self.get_page("net_wlan_essid_t.gch"))
        s5 = parse_tm(self.get_page("net_wlan_essid_t2.gch"))
        # Load WAN index 1
        hwan = self.get_page("net_ethwan_conf_t.gch")
        tmw = parse_tm(hwan)
        wan_name = tmw.get("IF_WANNAME1", "2_INTERNET_R_VID_")
        hwan1 = self.post_page("net_ethwan_conf_t.gch", {
            "IF_ACTION": "wanctype",
            "IF_INDEX": "1",
            "IF_NAME": wan_name,
            "IF_MULTIDISPLAY": "0",
            "IF_TYPE": "PPPoE",
            "IF_PROTOCOL": "IPv4",
            "_SESSION_TOKEN": get_session_token(hwan),
        })
        tmw1 = parse_tm(hwan1)
        return {
            "dns": (dhcp.get("DNSServer1"), dhcp.get("DNSServer2")),
            "lease": dhcp.get("LeaseTime"),
            "w24": {
                "radio": w24.get("RadioStatus"),
                "std": w24.get("Standard"),
                "ch": w24.get("Channel"),
                "bw": w24.get("BandWidth"),
                "dtim": w24.get("DTIM"),
                "txpower": w24.get("TxPower"),
                "sgi": w24.get("SGIEnabled"),
                "ssid": s24.get("ESSID"),
                "security": s24.get("BeaconType"),
                "vap_iso": s24.get("VapIsolationEnable"),
                "enable": s24.get("Enable"),
                "maxuser": s24.get("MaxUserNum"),
            },
            "w5": {
                "radio": w5.get("RadioStatus"),
                "std": w5.get("Standard"),
                "ch": w5.get("Channel"),
                "bw": w5.get("BandWidth"),
                "sideband": w5.get("SideBand"),
                "dtim": w5.get("DTIM"),
                "txpower": w5.get("TxPower"),
                "sgi": w5.get("SGIEnabled"),
                "ssid": s5.get("ESSID"),
                "security": s5.get("BeaconType"),
                "vap_iso": s5.get("VapIsolationEnable"),
                "enable": s5.get("Enable"),
                "maxuser": s5.get("MaxUserNum"),
            },
            "wan": {
                "name": wan_name,
                "user": tmw1.get("UserName1"),
                "ip": tmw1.get("IPAddress1"),
                "status": tmw1.get("ConnStatus1"),
            },
        }

    def set_dhcp(self, dns1: str, dns2: str, lease: int):
        page = "net_dhcp_dynamic_t.gch"
        h = self.get_page(page)
        tm = parse_tm(h)
        payload = parse_form_fields(h)
        for k in parse_js_array(h, "DHCPDYNAMIC_PARA") + parse_js_array(h, "DHCPBASIC_PARA"):
            payload[k] = "NULL"
        # Populate preserved & updated values as pageSetValue() does
        for k in ["ServerEnable", "BasicIPAddr", "SubMask", "MinAddress", "MaxAddress", "SubnetMask", "IPRouters", "EnableOpt125"]:
            if k in tm:
                payload[k] = tm[k]
        payload["DNSServer1"] = dns1
        payload["DNSServer2"] = dns2
        payload["DNSServer3"] = "0.0.0.0"
        payload["LeaseTime"] = str(lease)
        payload["DnsServerSource"] = "0"
        payload["IF_ACTION"] = "apply"
        payload["_SESSION_TOKEN"] = get_session_token(h)
        self.post_page(page, payload)

    def set_radio(
        self,
        band: str,
        channel: str = None,
        bw: str = None,
        sideband: str = None,
        radio_on: bool = True,
        standard: str = None,
        dtim: int = None,
        txpower: str = None,
        sgi: bool = None,
    ):
        page = "net_11n_conf_t.gch" if band == "2.4G" else "net_11n_conf_t2.gch"
        h = self.get_page(page)
        tm = parse_tm(h)
        payload = parse_form_fields(h)
        for k in parse_js_array(h, "CONFIG_PARA"):
            payload[k] = "NULL"
        payload["RadioStatus"] = "1" if radio_on else "0"
        if channel:
            payload["Channel"] = str(channel)
            payload["AutoChannelEnabled"] = "0"
        if bw:
            payload["BandWidth"] = bw
        if sideband:
            payload["SideBand"] = sideband
        if standard == "g,n":
            payload["Standard"] = "g,n"
            payload["BasicDataRates"] = "1,2,5.5,11,6,9,12,18,24"
            payload["OpDataRates"] = "1,2,5.5,11,6,9,12,18,24,36,48,54"
            payload["11nMode"] = "1"
            payload["11axMode"] = "0"
            payload["11axOnly"] = "0"
            payload["GreenField"] = "0"
        if dtim is not None:
            payload["DTIM"] = str(dtim)
        if txpower:
            payload["TxPower"] = txpower
        if sgi is not None:
            payload["SGIEnabled"] = "1" if sgi else "0"
        if "IF_VIEWID" in tm and tm["IF_VIEWID"]:
            payload["IF_VIEWID"] = tm["IF_VIEWID"]
        payload["IF_ACTION"] = "apply"
        payload["IF_CONFIGTAG"] = "Y"
        payload["_SESSION_TOKEN"] = get_session_token(h)
        self.post_page(page, payload)

    def set_ssid(self, band: str, ssid: str = None, max_user: int = 32, vap_isolation: bool = None):
        page = "net_wlan_essid_t.gch" if band == "2.4G" else "net_wlan_essid_t2.gch"
        h = self.get_page(page)
        tm = parse_tm(h)
        payload = parse_form_fields(h)
        for k in parse_js_array(h, "CONFIG_PARA"):
            payload[k] = "NULL"
        payload["Enable"] = "1"
        payload["ESSID"] = ssid if ssid is not None else tm.get("ESSID", "")
        payload["ESSIDHideEnable"] = tm.get("ESSIDHideEnable", "0")
        if vap_isolation is None:
            payload["VapIsolationEnable"] = tm.get("VapIsolationEnable", "0")
        else:
            payload["VapIsolationEnable"] = "1" if vap_isolation else "0"
        payload["MaxUserNum"] = str(max_user)
        payload["InstExist"] = "1"
        payload["Priority"] = tm.get("Priority", "0")
        payload["IF_VIEWID"] = tm.get("IF_VIEWID") or ("IGD.LD1.WLAN1" if band == "2.4G" else "IGD.LD1.WLAN5")
        payload["IF_ACTION"] = "apply"
        payload["IF_CONFIGTAG"] = "Y"
        payload["_SESSION_TOKEN"] = get_session_token(h)
        self.post_page(page, payload)

    def set_security_open(self, band: str):
        page = "net_wlan_secrity_t.gch" if band == "2.4G" else "net_wlan_secrity_t2.gch"
        h = self.get_page(page)
        tm = parse_tm(h)
        payload = parse_form_fields(h)
        for k in parse_js_array(h, "CONFIG_PARA"):
            payload[k] = "NULL"
        payload["BeaconType"] = "None"
        payload["IF_ACTION"] = "apply"
        payload["IF_CONFIGTAG"] = "Y"
        payload["IF_PSKTAG"] = "N"
        payload["IF_WEPKEYTAG"] = "N"
        payload["IF_VIEWID"] = tm.get("IF_VIEWID") or ("IGD.LD1.WLAN1" if band == "2.4G" else "IGD.LD1.WLAN5")
        payload["_SESSION_TOKEN"] = get_session_token(h)
        self.post_page(page, payload)

    def set_pppoe(self, new_user: str, new_pass: str):
        page = "net_ethwan_conf_t.gch"
        h = self.get_page(page)
        tm = parse_tm(h)
        wan_name = tm.get("IF_WANNAME1", "2_INTERNET_R_VID_")
        h1 = self.post_page(page, {
            "IF_ACTION": "wanctype",
            "IF_INDEX": "1",
            "IF_NAME": wan_name,
            "IF_MULTIDISPLAY": "0",
            "IF_TYPE": "PPPoE",
            "IF_PROTOCOL": "IPv4",
            "_SESSION_TOKEN": get_session_token(h),
        })
        tm1 = parse_tm(h1)
        payload = parse_form_fields(h1)
        ppp_para = parse_js_array(h1, "PPP_PARA")
        for k in ppp_para:
            payload[k + "1"] = "NULL"
        # Populate ONLY the exact fields set by browser pageSetValue() for PPPoE IPv4
        payload["IPMode1"] = "1"
        payload["TransType1"] = "PPPoE"
        payload["ATMLinkType1"] = "EoA"
        payload["UserName1"] = new_user
        payload["Password1"] = new_pass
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
        payload["MTU1"] = tm1.get("MTU1", "1492")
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
            resp = self.post_page(page, payload, timeout=8)
            tmr = parse_tm(resp)
            print(f"  [info] WAN apply resp: err={tmr.get('IF_ERRORSTR')} id={tmr.get('IF_ERRORID')} user={tmr.get('UserName1')}")
        except Exception as e:
            # Expected timeout/reset when WAN reconnects to new PPPoE IP
            print(f"  [info] WAN apply returned ({type(e).__name__}), menunggu reconnect...")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host")
    ap.add_argument("--port", type=int, default=0, help="0 = auto-detect (:8080 / :80)")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--dns1", default="10.10.10.1")
    ap.add_argument("--dns2", default="1.1.1.1")
    ap.add_argument("--lease", type=int, default=3600)
    ap.add_argument("--ch24")
    ap.add_argument("--ch5")
    ap.add_argument("--sideband5", default="Upper")
    ap.add_argument("--ssid24")
    ap.add_argument("--ssid5")
    ap.add_argument("--open-wifi", action="store_true")
    ap.add_argument("--tune-class", action="store_true")
    ap.add_argument("--skip-dhcp", action="store_true")
    ap.add_argument("--pppoe-user")
    ap.add_argument("--pppoe-pass", default=get_env("GGC_PPPOE_DEFAULT_PASS", ""))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    c = GGCClient(args.host, args.port if args.port else None)
    c.login()
    try:
        if args.audit and not args.apply:
            print(c.audit())
            return
        if args.apply:
            print("BEFORE:", c.audit())
            if not args.skip_dhcp:
                c.set_dhcp(args.dns1, args.dns2, args.lease)
                print("  DHCP applied.")
            if args.ch24 or args.tune_class:
                c.set_radio(
                    "2.4G",
                    channel=args.ch24,
                    bw="20Mhz" if args.ch24 else None,
                    radio_on=True,
                    standard="g,n" if args.tune_class else None,
                    dtim=3 if args.tune_class else None,
                    txpower="80%" if args.tune_class else None,
                    sgi=True if args.tune_class else None,
                )
                print("  2.4G Radio applied.")
            if args.ch5 or args.tune_class:
                c.set_radio(
                    "5G",
                    channel=args.ch5,
                    bw="40Mhz" if args.ch5 else None,
                    sideband=args.sideband5 if args.ch5 else None,
                    radio_on=True,
                    dtim=3 if args.tune_class else None,
                    txpower="100%" if args.tune_class else None,
                    sgi=True if args.tune_class else None,
                )
                print("  5G Radio applied.")
                time.sleep(1.5)
            if args.ssid24 or args.tune_class:
                c.set_ssid("2.4G", args.ssid24, 32, vap_isolation=True if args.tune_class else None)
                print("  2.4G SSID/Isolation applied.")
            if args.ssid5 or args.tune_class:
                c.set_ssid("5G", args.ssid5, 32, vap_isolation=True if args.tune_class else None)
                print("  5G SSID/Isolation applied.")
            if args.open_wifi:
                c.set_security_open("2.4G")
                c.set_security_open("5G")
                print("  2.4G & 5G Security set to Open (None).")
            print("VERIFY:", c.audit())
            if args.pppoe_user:
                c.set_pppoe(args.pppoe_user, args.pppoe_pass)
                print(f"  WAN PPPoE switched to {args.pppoe_user}.")
    finally:
        if not (args.apply and args.pppoe_user):
            c.logout()


if __name__ == "__main__":
    main()
