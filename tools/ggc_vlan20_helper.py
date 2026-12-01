#!/usr/bin/env python3
"""Helper konfigurasi paralel SSID2 (WLAN2/WLAN6) & WAN2 (BRIDGE VLAN 20) untuk GGC-Link G680L-XPON."""
import sys
import time
from config import get_env
from ggc_tool import GGCClient, parse_tm, parse_js_array, parse_form_fields, get_session_token


def get_wlan_info(c: GGCClient, band: str, viewid: str) -> dict:
    page = "net_wlan_essid_t.gch" if band == "2.4G" else "net_wlan_essid_t2.gch"
    h0 = c.get_page(page)
    p0 = parse_form_fields(h0)
    p0["IF_VIEWID"] = viewid
    p0["_SESSION_TOKEN"] = get_session_token(h0)
    h1 = c.post_page(page, p0)
    tm1 = parse_tm(h1)
    return {
        "viewid": tm1.get("IF_VIEWID"),
        "enable": tm1.get("Enable"),
        "ssid": tm1.get("ESSID"),
        "hide": tm1.get("ESSIDHideEnable"),
        "vap_iso": tm1.get("VapIsolationEnable"),
        "max_user": tm1.get("MaxUserNum"),
        "security": tm1.get("BeaconType"),
    }


def set_wlan_ssid(c: GGCClient, band: str, viewid: str, ssid: str, max_user: int, vap_isolation: bool = True, enable: bool = True):
    page = "net_wlan_essid_t.gch" if band == "2.4G" else "net_wlan_essid_t2.gch"
    h0 = c.get_page(page)
    p0 = parse_form_fields(h0)
    p0["IF_VIEWID"] = viewid
    p0["_SESSION_TOKEN"] = get_session_token(h0)
    h1 = c.post_page(page, p0)
    tm1 = parse_tm(h1)
    payload = parse_form_fields(h1)
    for k in parse_js_array(h1, "CONFIG_PARA"):
        payload[k] = "NULL"
    if enable:
        payload["Enable"] = "1"
        payload["ESSID"] = ssid
        payload["ESSIDHideEnable"] = "0"
        payload["VapIsolationEnable"] = "1" if vap_isolation else "0"
        payload["MaxUserNum"] = str(max_user)
        payload["InstExist"] = "1"
    else:
        payload["Enable"] = "0"
    payload["Priority"] = tm1.get("Priority", "0") or "0"
    payload["IF_VIEWID"] = viewid
    payload["IF_ACTION"] = "apply"
    payload["IF_CONFIGTAG"] = "Y"
    payload["_SESSION_TOKEN"] = get_session_token(h1)
    h2 = c.post_page(page, payload)
    tm2 = parse_tm(h2)
    print(f"  [SSID] {band} {viewid}: err={tm2.get('IF_ERRORSTR')} enable={tm2.get('Enable')} ssid={tm2.get('ESSID')} vapiso={tm2.get('VapIsolationEnable')} max={tm2.get('MaxUserNum')}")


def set_wlan_open(c: GGCClient, band: str, viewid: str):
    page = "net_wlan_secrity_t.gch" if band == "2.4G" else "net_wlan_secrity_t2.gch"
    h0 = c.get_page(page)
    p0 = parse_form_fields(h0)
    p0["IF_VIEWID"] = viewid
    p0["_SESSION_TOKEN"] = get_session_token(h0)
    h1 = c.post_page(page, p0)
    payload = parse_form_fields(h1)
    for k in parse_js_array(h1, "CONFIG_PARA"):
        payload[k] = "NULL"
    payload["BeaconType"] = "None"
    payload["IF_ACTION"] = "apply"
    payload["IF_CONFIGTAG"] = "Y"
    payload["IF_PSKTAG"] = "N"
    payload["IF_WEPKEYTAG"] = "N"
    payload["IF_VIEWID"] = viewid
    payload["_SESSION_TOKEN"] = get_session_token(h1)
    h2 = c.post_page(page, payload)
    tm2 = parse_tm(h2)
    print(f"  [SEC]  {band} {viewid}: err={tm2.get('IF_ERRORSTR')} beacon={tm2.get('BeaconType')}")


def get_wan_details(c: GGCClient, quiet: bool = False):
    page = "net_ethwan_conf_t.gch"
    h0 = c.get_page(page)
    tm0 = parse_tm(h0)
    instnum = int(tm0.get("IF_INSTNUM", "0"))
    if not quiet:
        print(f"  [WAN] IF_INSTNUM={instnum} bitBind_enable={[tm0.get(f'Frm_bitBind_enable_{i}') for i in range(1, 13)]}")
    wans = []
    for idx in range(instnum):
        wname = tm0.get(f"IF_WANNAME{idx}", "")
        wid = tm0.get(f"IF_WANIDENTITY{idx}", "")
        # Determine IF_TYPE
        if "_B_" in wname:
            wtype = "BRIDGE"
        elif "WCPPP" in wid:
            wtype = "PPPoE"
        else:
            wtype = "DHCP"
        h_idx = c.post_page(page, {
            "IF_ACTION": "wanctype",
            "IF_INDEX": str(idx),
            "IF_NAME": wname,
            "IF_MULTIDISPLAY": "0",
            "IF_TYPE": wtype,
            "IF_PROTOCOL": "",
            "_SESSION_TOKEN": get_session_token(h0),
        })
        tmi = parse_tm(h_idx)
        wans.append({
            "idx": idx,
            "name": wname,
            "id": wid,
            "type": tmi.get("IF_TYPE"),
            "vlan": tmi.get(f"VLANID{idx}"),
            "mtu": tmi.get(f"MTU{idx}"),
            "wbd": tmi.get(f"WBDMode{idx}"),
            "bitBind": tmi.get(f"bitBind{idx}"),
            "serv": tmi.get(f"StrServList{idx}"),
            "user": tmi.get(f"UserName{idx}"),
            "status": tmi.get(f"ConnStatus{idx}"),
        })
        h0 = h_idx
    return wans


def unbind_ssid2_from_wan1(c: GGCClient):
    """Lepas centang bitBind6 & bitBind10 dari WAN1 (index=1) tanpa mengubah PPPoE atau bitBind1/5/9."""
    page = "net_ethwan_conf_t.gch"
    h = c.get_page(page)
    tm = parse_tm(h)
    wan_name = tm.get("IF_WANNAME1", "2_INTERNET_R_VID_")
    h1 = c.post_page(page, {
        "IF_ACTION": "wanctype",
        "IF_INDEX": "1",
        "IF_NAME": wan_name,
        "IF_MULTIDISPLAY": "0",
        "IF_TYPE": "PPPoE",
        "IF_PROTOCOL": "IPv4",
        "_SESSION_TOKEN": get_session_token(h),
    })
    tm1 = parse_tm(h1)
    old_bind = tm1.get("bitBind1", "100010001000")
    bind_list = list(old_bind.ljust(12, "0"))
    # bit 6 is index 5, bit 10 is index 9
    bind_list[5] = "0"
    bind_list[9] = "0"
    new_bind = "".join(bind_list)
    print(f"  [WAN1] Unbinding b6/b10 on {wan_name}: {old_bind} -> {new_bind}")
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
    payload["bitBind1"] = new_bind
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
    h2 = c.post_page(page, payload, timeout=12)
    tm2 = parse_tm(h2)
    print(f"  [WAN1] Apply result: err={tm2.get('IF_ERRORSTR')} bitBind1={tm2.get('bitBind1')}")


def create_wan2_bridge_vlan20(c: GGCClient):
    """Buat WAN2 (index=2) BRIDGE IPv4 VLAN 20 dengan binding HANYA bitBind6 & bitBind10."""
    page = "net_ethwan_conf_t.gch"
    h0 = c.get_page(page)
    tm0 = parse_tm(h0)
    instnum = tm0.get("IF_INSTNUM", "2")
    # Switch mode to BRIDGE first (as Change_mode() does in browser)
    p_mode = parse_form_fields(h0)
    p_mode["IF_NAME"] = "Create WAN Connection"
    p_mode["IF_TYPE"] = "BRIDGE"
    p_mode["IF_PROTOCOL"] = "IPv4"
    p_mode["_SESSION_TOKEN"] = get_session_token(h0)
    h1 = c.post_page(page, p_mode)
    tm1 = parse_tm(h1)
    idx = tm1.get("IF_INSTNUM", instnum)
    payload = parse_form_fields(h1)
    for k in parse_js_array(h1, "BRIDGE_PARA"):
        payload[k + idx] = "NULL"
    payload[f"IPMode{idx}"] = "1"
    payload["IF_TYPE"] = "BRIDGE"
    payload[f"ATMLinkType{idx}"] = "EoA"
    payload["IF_INDEX"] = idx
    # bitBind: bit 6 (SSID2 2.4G) and bit 10 (SSID2 5G) = 000001000100
    payload[f"bitBind{idx}"] = "000001000100"
    payload[f"dhcpEnable{idx}"] = "0"
    payload[f"StrServList{idx}"] = "INTERNET"
    payload[f"DSCP{idx}"] = "-1"
    payload[f"WBDMode{idx}"] = "2"
    payload[f"Priority{idx}"] = "0"
    payload[f"VLANID{idx}"] = "20"
    payload[f"MCVlANID{idx}"] = "-1"
    payload[f"Enable{idx}"] = "1"
    payload[f"IsADSL{idx}"] = "0"
    payload["IF_ACTION"] = "new"
    payload["IF_MULTIDISPLAY"] = "0"
    payload["_SESSION_TOKEN"] = get_session_token(h1)
    h2 = c.post_page(page, payload, timeout=15)
    tm2 = parse_tm(h2)
    print(f"  [WAN2] Create BRIDGE VLAN 20 result: err={tm2.get('IF_ERRORSTR')} param={tm2.get('IF_ERRORPARAM')} instnum={tm2.get('IF_INSTNUM')} wan2_name={tm2.get(f'IF_WANNAME{idx}')}")


def disable_local_dhcp_for_hotspot(c: GGCClient):
    """Kunci Port DHCP Mode SSID2 ke WAN (LdarRule5=2) dan matikan DHCP Server lokal (ServerEnable=0)."""
    page_m = "net_dhcp_mode_t.gch"
    hm = c.get_page(page_m)
    tmm = parse_tm(hm)
    pm = parse_form_fields(hm)
    for i in range(12):
        pm[f"LdarRule{i}"] = "2" if i == 5 else (tmm.get(f"LdarRule{i}") or "0")
        pm[f"VendorClassID{i}"] = tmm.get(f"VendorClassID{i}", "")
    pm["IF_ACTION"] = "apply"
    pm["_SESSION_TOKEN"] = get_session_token(hm)
    hm2 = c.post_page(page_m, pm)
    print(f"  [DHCP Mode] err={parse_tm(hm2).get('IF_ERRORSTR')} LdarRule5={parse_tm(hm2).get('LdarRule5')}")

    page_d = "net_dhcp_dynamic_t.gch"
    hd = c.get_page(page_d)
    tmd = parse_tm(hd)
    pd = parse_form_fields(hd)
    for k in parse_js_array(hd, "DHCP_PARA"):
        pd[k] = tmd.get(k, "NULL")
    pd["ServerEnable"] = "0"
    pd["RelayEnable"] = "0"
    pd["IF_ACTION"] = "apply"
    pd["_SESSION_TOKEN"] = get_session_token(hd)
    hd2 = c.post_page(page_d, pd)
    print(f"  [DHCP Server] err={parse_tm(hd2).get('IF_ERRORSTR')} ServerEnable={parse_tm(hd2).get('ServerEnable')}")


if __name__ == "__main__":
    host = sys.argv[1]
    action = sys.argv[2] if len(sys.argv) > 2 else "audit"
    c = GGCClient(host)
    c.login()
    try:
        if action == "audit":
            print(f"=== AUDIT {host} ===")
            print("  WLAN1 (2.4G SSID1):", get_wlan_info(c, "2.4G", "IGD.LD1.WLAN1"))
            print("  WLAN2 (2.4G SSID2):", get_wlan_info(c, "2.4G", "IGD.LD1.WLAN2"))
            print("  WLAN5 (5G   SSID1):", get_wlan_info(c, "5G", "IGD.LD1.WLAN5"))
            print("  WLAN6 (5G   SSID2):", get_wlan_info(c, "5G", "IGD.LD1.WLAN6"))
            for w in get_wan_details(c):
                print("  WAN:", w)
        elif action == "apply":
            print(f"=== APPLY HOTSPOT VLAN 20 ON {host} ===")
            wans = get_wan_details(c)
            if len(wans) > 1 and len(wans[1]["bitBind"] or "") >= 10:
                b = wans[1]["bitBind"]
                if b[5] == "1" or b[9] == "1":
                    unbind_ssid2_from_wan1(c)
                    time.sleep(2)
            set_wlan_ssid(c, "2.4G", "IGD.LD1.WLAN2", "smknuda@net", 20, True)
            set_wlan_open(c, "2.4G", "IGD.LD1.WLAN2")
            set_wlan_ssid(c, "5G", "IGD.LD1.WLAN6", "smknuda@net_5G", 32, True)
            set_wlan_open(c, "5G", "IGD.LD1.WLAN6")
            if len(wans) < 3:
                create_wan2_bridge_vlan20(c)
            else:
                print("  [WAN2] Sudah ada WAN index>=2, skip create.")
            disable_local_dhcp_for_hotspot(c)
            print(f"=== VERIFY {host} ===")
            print("  WLAN1 (2.4G SSID1):", get_wlan_info(c, "2.4G", "IGD.LD1.WLAN1"))
            print("  WLAN2 (2.4G SSID2):", get_wlan_info(c, "2.4G", "IGD.LD1.WLAN2"))
            print("  WLAN5 (5G   SSID1):", get_wlan_info(c, "5G", "IGD.LD1.WLAN5"))
            print("  WLAN6 (5G   SSID2):", get_wlan_info(c, "5G", "IGD.LD1.WLAN6"))
            for w in get_wan_details(c):
                print("  WAN:", w)
        elif action == "disable_ssid1":
            print(f"=== DISABLE SSID1 & LOCAL DHCP ON {host} ===")
            set_wlan_ssid(c, "2.4G", "IGD.LD1.WLAN1", "", 32, True, enable=False)
            set_wlan_ssid(c, "5G", "IGD.LD1.WLAN5", "", 32, True, enable=False)
            disable_local_dhcp_for_hotspot(c)
            print("  WLAN1 (2.4G SSID1):", get_wlan_info(c, "2.4G", "IGD.LD1.WLAN1"))
            print("  WLAN2 (2.4G SSID2):", get_wlan_info(c, "2.4G", "IGD.LD1.WLAN2"))
            print("  WLAN5 (5G   SSID1):", get_wlan_info(c, "5G", "IGD.LD1.WLAN5"))
            print("  WLAN6 (5G   SSID2):", get_wlan_info(c, "5G", "IGD.LD1.WLAN6"))
    finally:
        c.logout()
