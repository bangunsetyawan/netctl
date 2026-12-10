# BRIEF ROLLBACK JARINGAN KE MODE HARIAN (PASCA-UJIAN ASAS GANJIL 2026/2027)

- **Tanggal Disusun:** 10 Desember 2026 (untuk dieksekusi setelah Ujian Susulan 11 Desember 2026 selesai)
- **Workspace:** `/home/nomena/projects/mikrotik-smk`
- **Target Rollback:** `GGC-01` s/d `GGC-08` (`10.10.10.101`–`10.10.10.108`) + MikroTik Core `RB750Gr3` (`10.10.10.1`)
- **DIKECUALIKAN (SKIP DULU):** **`PW-01` (`10.10.10.109`, Ruang 9) JANGAN DISENTUH** pada sesi rollback ini.

---

## 1. Kondisi Awal (Live Saat Ini — Mode Ujian Dual-WAN PPPoE)

Referensi lengkap kondisi saat ini: `docs/BRIEF_UPDATE_JARINGAN_DUAL_PPPOE_UJIAN_03DES2026.md`.

1. **Armada `GGC-01..08` (`10.10.10.101`–`.108`):**
   - **WAN1 (`GGC-01..08`):** PPPoE manajemen & Wi-Fi `Pengawas` (`WLAN1` 2.4G ON di `GGC-01, 03, 05, 07, 08`).
   - **WAN2 (`ujian1..ujian8` → `10.10.10.41`–`.48`):** Route PPPoE untagged untuk `CBT_RUANG_1..8` (`WLAN2` 2.4G & `WLAN6` 5G, WPA2).
   - **DHCP Lokal ONT:** `ServerEnable=1`, `LdarRule5=0`, `DNSServer1=10.10.10.1`.
2. **MikroTik `RB750Gr3` (`10.10.10.1`):**
   - PPPoE server `service_pppoesmknuda`: `one-session-per-host=no`.
   - Hotspot `hs-smknuda` (VLAN 20): **DISABLED**.
   - Firewall ujian aktif: `10a` (Fast-Reject DoT 853), `10.` (Blokir Internet Hotspot VLAN 20), `11.` (Blokir Internet PPPoE Kelas).
   - DNS Static `[UJIAN-PROBE]` (19 domain) & Force DNS NAT `#7/#8`: **AKTIF**.

---

## 2. Target Akhir (Mode Harian)

1. **`GGC-01..08`:**
   - **WAN1 (`GGC-01..08`):** TETAP UTUH (jangan diubah/dihapus — khusus jalur pantau & kontrol).
   - **WAN2:** Hapus Route PPPoE `ujian1..8` → ganti kembali menjadi **Bridge VLAN 20** (port binding `SSID2` + `SSID6`).
   - **DHCP Lokal ONT:** Matikan kembali (`ServerEnable=0`, `LdarRule5=2`) agar DHCP penuh ditangani `RB750Gr3` (`172.16.20.0/22`).
   - **Wi-Fi Slot 1 (`WLAN1` 2.4G & `WLAN5` 5G):** **OFF** (matikan `Pengawas`).
   - **Wi-Fi Slot 2 (`WLAN2` 2.4G & `WLAN6` 5G):** **ON**, **OPEN** (tanpa password):
     - `2.4 GHz`: **`smknuda@net`**
     - `5 GHz`: **`smknuda@net_5G`**
   - **Channel:** Pertahankan sesuai `inventory/devices.json` (`target_ch24` / `target_ch5`).
2. **`RB750Gr3` (`10.10.10.1`):**
   - Nonaktifkan seluruh rule blokir ujian (`10a`, `10.`, `11.`, pastikan `10b`/`10c` tetap disabled), Force DNS NAT `#7/#8`, dan DNS Static `[UJIAN-PROBE]`.
   - Aktifkan kembali Hotspot Server `hs-smknuda` (VLAN 20).
   - Kembalikan PPPoE server `service_pppoesmknuda` → `one-session-per-host=yes` (setelah sesi `ujian1..8` seluruhnya putus/hilang).
3. **`PW-01` (`10.10.10.109`):** **SKIP** — jangan diubah.

---

## 3. Alur Eksekusi Bertahap (WAJIB BERURUTAN & VERIFIKASI TIAP TAHAP)

> **Aturan Keras:** Baca `AGENTS.md` terlebih dahulu. Jangan menyentuh `siakanuda2`, user `SERVER`/`admin`/`muse`, `ADMIN_TRUSTED`, atau `PW-01`. Tunggu konfirmasi Beng di tiap jeda tahap jika ada anomali.

### Tahap 1 — Audit Baseline Live (Read-Only)
1. Cek koneksi & status `GGC-01..08` serta `RB750Gr3`:
   - `python3 tools/netctl.py drift`
   - SSH `admin@10.10.10.1`: cek `/ppp/active/print`, `/ip/hotspot/print`, `/ip/firewall/filter/print where comment~"UJIAN"`, `/ip/firewall/nat/print where comment~"UJIAN"`, `/ip/dns/static/print where comment~"UJIAN"`.
2. Pastikan 8/8 `GGC-01..08` online dan WAN1 stabil sebelum mulai menyentuh WAN2.

### Tahap 2 — Pilot Test 1 Unit (`GGC-01` / `10.10.10.101`)
Manfaatkan utilitas yang sudah ada di `tools/ggc_tool.py`, `tools/ggc_vlan20_helper.py` (`get_wan_details`, `create_wan2_bridge_vlan20`, `disable_local_dhcp_for_hotspot`, `set_wlan_ssid`, `set_wlan_open`), dan `tools/netctl.py`:
1. Inspeksi WAN list `GGC-01` (`get_wan_details`) → pastikan **hanya menghapus WAN2 (`ujian1`)**, **JANGAN menyentuh WAN1 (`GGC-01`)**.
2. Buat kembali **WAN2 Bridge VLAN 20** (`create_wan2_bridge_vlan20`, binding ke `SSID2` & `SSID6`).
3. Matikan DHCP lokal ONT (`disable_local_dhcp_for_hotspot` → `ServerEnable=0`, `LdarRule5=2`).
4. Matikan `WLAN1` (`Pengawas`) dan set `WLAN2` = `smknuda@net` (OPEN), `WLAN6` = `smknuda@net_5G` (OPEN), `vapiso=1`.
5. Reboot `GGC-01` jika diperlukan dan verifikasi:
   - `GGC-01` (`10.10.10.101`) kembali UP, sesi `ujian1` (`10.10.10.41`) hilang di `RB750Gr3`.
   - `get_wan_details` menunjukkan WAN1 PPPoE + WAN2 Bridge VLAN 20.
   - Laporkan hasil pilot `GGC-01` ke Beng sebelum lanjut ke Tahap 3.

### Tahap 3 — Rollout Massal (`GGC-02` s/d `GGC-08`)
Setelah `GGC-01` terverifikasi 100% bersih:
1. Terapkan prosedur identik pada `GGC-02` s/d `GGC-08` (bisa bertahap 2–3 unit atau loop aman dengan verifikasi per unit).
2. Pastikan seluruh sesi `ujian2`–`ujian8` (`10.10.10.42`–`.48`) hilang dari `/ppp/active/print`, dan seluruh `GGC-01..08` (`10.10.10.101`–`.108`) tetap UP normal.

### Tahap 4 — Rollback `RB750Gr3` (`10.10.10.1`) ke Mode Harian
1. Aktifkan Hotspot `hs-smknuda` (VLAN 20).
2. Disable firewall filter ujian (`10a`, `10.`, `11.`), Force DNS NAT ujian (`#7`, `#8`), dan DNS Static `[UJIAN-PROBE]`.
   *(Cek juga apakah `python3 tools/netctl.py mode harian` hanya menyentuh GGC + RB750Gr3 — pastikan tidak menyentuh `PW-01`.)*
3. Kembalikan `/interface/pppoe-server/server/set [find service-name=service_pppoesmknuda] one-session-per-host=yes`.

### Tahap 5 — Verifikasi Akhir Live
1. Jalankan `python3 tools/netctl.py drift` → pastikan `GGC-01..08` sesuai target harian (`smknuda@net` & `smknuda@net_5G`, Bridge VLAN 20, `Pengawas` OFF).
2. Cek `/ppp/active/print` di `RB750Gr3` → `GGC-01..08` UP, `ujian1..8` = 0 sesi.
3. Cek `/ip/hotspot/print` & `/ip/dhcp-server/lease/print` pada `br-hotspot-vlan20` → Hotspot aktif dan siap melayani klien harian.
4. Minta Beng uji konek HP ke `smknuda@net` & `smknuda@net_5G` untuk memastikan halaman login Hotspot muncul & internet normal.
