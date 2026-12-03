# BRIEF PENGENALAN & SOP OPERASIONAL JARINGAN SMK NU DARUSSALAM (UNTUK MEMORI MUS)

**Pemilik & Mandor Utama:** Bangun Setyawan (panggil: **Beng**)  
**Tanggal Baseline:** 03 Desember 2026  
**Lokasi Kerja Eksekusi:** PC `nomena` (`/home/nomena/projects/mikrotik-smk/`) & Server `smknuda2` (`10.10.11.74` / `10.10.10.10` / Tailscale `100.98.131.115`, folder `/home/smknuda2/mikrotik-smk/`)

---

## 1. Peran & Jalur Akses Mus di Jaringan Sekolah
Mus beroperasi dari cloud dan memiliki akses SSH ke server lokal **`smknuda2`** (`10.10.11.74`) yang berada langsung di segmen `ADMIN_TRUSTED` jaringan SMK NU Darussalam.
Di dalam `/home/smknuda2/mikrotik-smk/` sudah terpasang lengkap:
- **`.env`** (kredensial aktif untuk OLT, Switch TP-Link, dan seluruh router GGC-Link — `chmod 600`, jangan pernah ditampilkan mentah di chat).
- **`inventory/devices.json`** (*Single Source of Truth* daftar perangkat, IP, port OLT, MAC WAN/PON, channel, dan standar SSID).
- **`tools/netctl.py`** dan skrip pendukung (Python 3 murni tanpa dependency eksternal).
- **Daemon `netctl-web.service`** yang berjalan 24/7 menjalankan Web Panel PWA (`http://10.10.11.74:8088` / `http://100.98.131.115:8088`) sekaligus Blackbox Syslog Receiver (`UDP :5140` → `data/telemetry.db`).

---

## 2. Peta Infrastruktur Inti (Baseline 30 Nov 2026)

1. **MikroTik Core Router `RB750Gr3` (`10.10.10.1` — `750Gr3-Server`, RouterOS `v7.25`, tersedia update `v7.25.2`):**
   - Akses SSH dari `nomena` (lewat Tailscale subnet `10.10.10.10`) maupun `smknuda2`: `ssh admin@10.10.10.1` (key SSH aktif); user `muse` (`ssh muse@10.10.10.1`) memakai key `hatch` dari server Muse.
   - `ADMIN_TRUSTED` mencakup `10.10.11.74`, `10.10.10.10` (IP CBT/Tailscale `smknuda2`), `10.10.11.59`, `10.10.11.1–20`, dan `10.10.99.0/24`. Tersedia pula address-list `UJIAN_PPPOE_KELAS` (`10.10.10.11–10.10.10.109`) dan firewall filter rule #10–#11 (`[UJIAN] Blokir Internet...`, status `disabled=yes` saat mode harian).
   - **Port Fisik:**
     - `ether1-WAN`: `192.168.1.2/24` → Modem ZTE ISP `192.168.1.1` (~270M DL / ~135M UL).
     - `ether2-PPPOE`: `10.10.10.1/23` → Distribusi ke CRS309, TP-Link, OLT, Server (`10.10.11.x`), serta `vlan20-hotspot`.
     - `ether3-PONDOK`: `192.168.2.1/24` → Jalur HTB Pondok (terisolasi firewall dari jaringan SMK).
     - `Ether4`: `192.168.50.1/24` → Lab Komputer 20 PC + router `LAB-KOMPUTER` (`192.168.50.254`) + `vlan20-lab`.
     - `ether5-CADANGAN` (`ADMIN_IF`): **`10.10.99.1/24`** → **Port Darurat Fisik Beng** (Statik `.2–.9`, Pool `pool_ADMIN` `.10–.50`, `MAC-WinBox` khusus port ini).
   - **Hotspot Harian SMK (`VLAN 20`):** Bridge `br-hotspot-vlan20` (`172.16.20.1/22`, pool `172.16.20.10–172.16.23.254`), SSID **`smknuda@net`** & **`smknuda@net_5G`**, 1-Click Trial + akun `guru` (`smknuda`), akses lokal ke CBT **`10.10.10.10:80`** (`siakanuda.com`) diizinkan via Walled Garden & Bypass Queue.
   - **Simple Queue Hierarkis (`fq-codel-pppoe`, format RouterOS selalu `UPLOAD/DOWNLOAD`):**
     - `TOTAL_TRAFIC` (Induk): `max-limit=130M/200M`
     - `1_SERVER_LAN` (`10.10.11.0/24`, Prio 1): `limit-at=15M/20M`, `max-limit=100M/150M`
     - `1b_KANTOR_SMK_RUIJIE` (`10.10.11.126/32`, Prio 2): `limit-at=10M/15M`, `max-limit=100M/100M` (Burst `150M/150M`)
     - `2_SMK_PPPOE` (`10.10.10.0/24`, Prio 3): `limit-at=50M/85M`, `max-limit=120M/180M` (anak PPPoE profil `SMK_50` / `SMK_100`)
     - `3_LAB_KOMPUTER` (`192.168.50.0/24`, Prio 4): `limit-at=15M/25M`, `max-limit=60M/80M`
     - `5_HOTSPOT_SMK` (`172.16.20.0/22`, Prio 5): `limit-at=20M/30M`, **`max-limit=80M/150M`**
     - `4_PONDOK` (`192.168.2.0/24`, Prio 6): Jam KBM (`06:30–12:30`) = `30M/30M` + Burst `45M` (`limit-at=15M/15M`); Jam Normal (`12:30–06:30`) = `90M/95M` (`limit-at=20M/25M`).

2. **MikroTik Core Switch `CRS309-1G-8S+` (`10.10.10.2` — `CRS309-Bridge`, RouterOS `v7.18.2`):**
   - Switch agregator SFP+ L2 Hardware Offload (`ssh admin@10.10.10.2`). Hanya `ssh` dan `winbox` dari subnet admin (`10.10.11.74/32`, `10.10.11.59/32`, `10.10.11.0/27`, `10.10.10.1/32`, `10.10.99.0/24`) yang aktif — `10.10.10.10/32` belum masuk whitelist SSH dan key `smknuda2` belum terpasang.

3. **Switch Distribusi `TP-Link TL-SG3210` (`10.10.10.3`):**
   - Membawa `VLAN 1 Untagged` (PPPoE & manajemen) + `VLAN 20 Tagged` (Hotspot). Dieksekusi via `tools/tplink_cli.py`.

4. **OLT EPON `HIOSO HA7302CST` (`10.10.10.4`):**
   - Melayani seluruh ONU produksi sekolah (**12/12 ONU Online** per 02 Des 2026: `GGC-01` s/d `GGC-08`, `PW-01`, `HUAWEI-01`, `HUAWEI-02`, `BDCOM-01`). Dicek via `tools/olt_telemetry.py`.

5. **Armada Endpoint Ruangan (`inventory/devices.json` — Baseline Ujian ASAS Ganjil 2026/2027, Update 03 Des 2026):**
   - **`GGC-01` s/d `GGC-08`** (`10.10.10.101` – `10.10.10.108`, Ruang 1–8, tipe `ggclink` ZTE OEM, semua **Online**):
     - **Mode Harian:** Slot 2 (`Bridge VLAN 20`) = `smknuda@net` & `smknuda@net_5G` (OPEN, Captive Portal `hs-smknuda`), Slot 1 OFF, DHCP lokal OFF (`ServerEnable=0`, `LdarRule5=2`).
     - **Mode Ujian Dual-WAN PPPoE (AKTIF per 03 Des 2026 — detail: `docs/BRIEF_UPDATE_JARINGAN_DUAL_PPPOE_UJIAN_03DES2026.md`):**
       - **WAN1 (`GGC-01..08`, `.101`–`.108`, Internet ON):** Khusus manajemen & **Wi-Fi Pengawas** (`WLAN1` 2.4G `SSID: Pengawas`, WPA2 `gurukuat`, aktif di `GGC-01`, `GGC-03`, `GGC-05`, `GGC-07`, `GGC-08`; OFF di `GGC-02, 04, 06`).
       - **WAN2 (`ujian1..ujian8`, `.41`–`.48`, Route PPPoE untagged, Internet BLOCKED):** Di-bind ke `SSID2+SSID6` (`CBT_RUANG_1`..`CBT_RUANG_8`, 2.4G & 5G nama kembar, WPA2 `smknuda1`..`smknuda8`, `max=32`, `vapiso=1`), DHCP lokal ON (`ServerEnable=1`, `LdarRule5=0`, `DNSServer1=10.10.10.1`).
   - **`PW-01`** (`10.10.10.109`, Ruang 9, tipe `xp80db`, **Online**):
     - **Mode Ujian (AKTIF per 03 Des 2026):** WAN1 PPPoE (`10.10.10.109`) + DHCP lokal ON (`192.168.1.2..100`), SSID `CBT_RUANG_9` (2.4G & 5G, WPA2 `smknuda9`), internet diblokir via `UJIAN_PPPOE_KELAS` + Rule #11. Dikelola via `tools/pw_tool.py`.
   - **`HUAWEI-01`** (`10.10.10.201`, Ruang Kepsek, Wi-Fi OFF) & **`HUAWEI-02`** (`10.10.10.202`, Lab FO, SSID `Lab. Fiber Optik` — ber-internet): PPPoE `SMK_100` (**Online**, di luar blokir `UJIAN_PPPOE_KELAS`).
   - **Proteksi & Optimalisasi Ujian ZyaCBT (`10.10.10.10`):**
     - `RB750Gr3`: `one-session-per-host=no` pada `service_pppoesmknuda`; Hotspot `hs-smknuda` OFF saat ujian; Rule #9 (`accept` TCP `10.10.10.10:80`), Rule `7b2` (`reject tcp-reset` TCP `10.10.10.10:443` khusus fallback HTTPS→HTTP CBT), Rule `10a` (`reject` DoT TCP 853), Rule `10.` (Drop VLAN 20), Rule `11.` (Drop PPPoE `UJIAN_PPPOE_KELAS`: `10.10.10.11–10.10.10.100` + `10.10.10.109`), NAT `#7/#8` Force DNS PPPoE Kelas, dan **19 DNS Static `[UJIAN-PROBE]`** → `10.10.10.10` (`ttl=1m`). Rule `10b` (QUIC 443) & `10c` (HTTPS 443 tcp-reset) **DISABLED** (memicu CPU 98% retry storm).
     - `smknuda2` (`zyacbt-web` Apache2): `/var/www/cbt-probe/` + `/etc/apache2/conf-available/cbt-connectivity-check.conf` membalas `/generate_204`, `/gen_204` (`HTTP 204`), `/hotspot-detect.html`, `/canonical.html`, dan `/success.txt` (`HTTP 200`) agar HP/Chromebook tidak memunculkan peringatan "Tidak ada koneksi internet".

---

## 3. Buku Komando & Daftar Lengkap Tools (`tools/`)

Saat Beng memberi perintah lewat chat, jalankan perintah berikut di `/home/smknuda2/mikrotik-smk` (atau `/home/nomena/projects/mikrotik-smk` di PC `nomena`):

```bash
cd /home/smknuda2/mikrotik-smk

# 1. tools/netctl.py — Kontrol utama GGC-01..08, MikroTik RB750Gr3, & Telemetry
python3 tools/netctl.py drift                        # Audit live OLT + PPPoE + GGC-01..08
python3 tools/netctl.py mode ujian all               # Dry-run Mode Ujian (Bridge VLAN 20)
python3 tools/netctl.py mode ujian all --apply       # Eksekusi Mode Ujian + auto-reboot + toggle RB750Gr3 (HS OFF, Rule #13/#14 ON, DNS Probe ON)
python3 tools/netctl.py mode harian all --apply      # Rollback ke Mode Harian (smknuda@net OPEN + HS ON + Rule #13/#14 OFF + DNS Probe OFF)
python3 tools/netctl.py sync all --apply             # Standarisasi drift SSID/Channel/MTU/Comment PPPoE
python3 tools/netctl.py pondok status                # Cek bandwidth 4_PONDOK
python3 tools/netctl.py pondok kbm --apply           # 30M/30M + Burst 45M
python3 tools/netctl.py pondok normal --apply        # 90M/95M
python3 tools/netctl.py telemetry report --hours 24  # Laporan Blackbox SQLite (telemetry.db)

#    Ganti SSID/Password custom pada GGC tertentu (--slot 1 = PPPoE, --slot 2 = VLAN 20):
NETCTL_PASS="passwordbaru123" python3 tools/netctl.py ssid \
  --slot 2 --name24 "CBT_RUANG_3" --name5 "CBT_RUANG_3" \
  --enable on --password-env NETCTL_PASS GGC-03 --apply

# 2. tools/pw_tool.py — Audit & kontrol ONT XP80DB (PW-01 Ruang 9 & PW-02)
python3 tools/pw_tool.py status PW-01                # Audit live PW-01 (OLT + PPPoE + WAN + DHCP + WLAN 2.4G/5G)
python3 tools/pw_tool.py mode ujian PW-01 --apply    # Set Mode Ujian PW-01 + auto-reboot (tambah --no-reboot jika tidak perlu reboot)
python3 tools/pw_tool.py mode harian PW-01 --apply   # Rollback Mode Harian PW-01

# 3. tools/olt_telemetry.py — Cek redaman optik Rx Power (dBm) & status semua ONU di OLT HIOSO
python3 tools/olt_telemetry.py

# 4. tools/tplink_cli.py — Eksekusi perintah CLI ke Switch TP-Link TL-SG3210 (10.10.10.3)
python3 tools/tplink_cli.py "show interface status"

# 5. tools/generate_poster_ujian.py — Generator Poster A4 PDF (QR Wi-Fi, Nama WiFi, Password, 10.10.10.10, Aturan)
python3 tools/generate_poster_ujian.py               # Generate 9 halaman A4 -> docs/poster-ujian/POSTER_UJIAN_9_RUANG_A4.pdf
python3 tools/generate_poster_ujian.py --only 1      # Generate contoh 1 ruang saja

# 6. Tools pendukung lainnya di tools/:
#    - tools/config.py             : loader kredensial .env (jangan tampilkan isi .env di chat!)
#    - tools/telemetry_db.py       : skema & query Blackbox SQLite (data/telemetry.db)
#    - tools/ggc_tool.py           : utilitas low-level GGC-Link
#    - tools/ggc_vlan20_helper.py  : helper konfigurasi Bridge VLAN 20 GGC-Link
#    - tools/fleet_audit.py        : audit cepat armada router
```

---

## 4. Aturan Pantangan Keras (Wajib Dipatuhi Mus & Agen Mana Pun)

1. **Dalam konteks operasi jaringan/MikroTik (netctl dkk), JANGAN menyentuh server `siakanuda2` (`10.10.11.59`)** — server itu bukan bagian dari jaringan yang dikelola netctl. **REVISI Beng 26 Nov 2026 20:47 WIB:** larangan ini HANYA berlaku untuk urusan MikroTik/jaringan; siakanuda2 adalah server Beng sendiri, Mus TETAP BOLEH mengaksesnya untuk tugas yang Beng perintahkan, dengan perintah eksplisit per tugas.
2. **DILARANG men-disable/menghapus user `SERVER`, `admin`, atau `muse`**, serta dilarang menghapus `/user ssh-keys` di `RB750Gr3` (`10.10.10.1`) maupun `CRS309` (`10.10.10.2`). Akun **`SERVER`** adalah akun WinBox pribadi milik Beng!
3. **DILARANG menghapus atau mempersempit `ADMIN_TRUSTED` & `ether5-CADANGAN` (`10.10.99.0/24`, `10.10.11.1–20`, `10.10.11.74`, `10.10.11.59`)** karena itu adalah jalur utama Tailscale dan jalur IP Statik Darurat Beng di lokasi.
4. **Perhatikan Format Bandwidth RouterOS:** Pada Simple Queue MikroTik, urutan angka `max-limit` dan `limit-at` selalu **`UPLOAD/DOWNLOAD`** (contoh: `80M/150M` berarti Upload `80M`, Download `150M`). Jangan pernah terbalik!
5. **Verifikasi Nyata Sebelum Klaim:** Selalu jalankan pengecekan live (`drift`, `olt_telemetry.py`, atau SSH print) sebelum dan sesudah eksekusi, dan laporkan angka apa adanya secara ringkas kepada Beng.
6. **JANGAN Mengaktifkan `action=reject reject-with=tcp-reset` pada Traffic Outbound Massal Port 443 (`Rule 10c`):** Pada ~200 HP siswa, `tcp-reset` massal pada HTTPS outbound memicu retry storm aplikasi background (~2,28 juta paket / 4 menit) yang melonjakkan CPU `RB750Gr3` ke 98%. Gunakan `action=drop` untuk blokir internet massal (cukup `reject` pada DoT port 853 dan `7b2` khusus tujuan `10.10.10.10:443`).
