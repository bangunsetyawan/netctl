# BRIEF PENGENALAN & SOP OPERASIONAL JARINGAN SMK NU DARUSSALAM (UNTUK MEMORI MUS)

**Pemilik & Mandor Utama:** Bangun Setyawan (panggil: **Beng**)  
**Tanggal Baseline:** 30 November 2026  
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
   - `PON 0/1/2` melayani seluruh ONU produksi sekolah (10/10 ONU Online per 30 Nov 2026: `GGC-01` s/d `GGC-08`, `HUAWEI-01`, `BDCOM-01`). Dicek via `tools/olt_telemetry.py`.

5. **Armada Endpoint Ruangan (`inventory/devices.json`):**
   - **`GGC-01` s/d `GGC-08`** (`10.10.10.101` – `10.10.10.108`, tipe `ggclink` ZTE OEM, semua **Online**; `GGC-09` `10.10.10.109` & `KANTOR-SMK` `10.10.10.110` **Offline**):
     - **Slot 1 (`SSID1` — WAN1 PPPoE NAT):** `RUANG_1` s/d `RUANG_9` (+ `_5G`) untuk mode fokus **Ujian**.
     - **Slot 2 (`SSID2` — WAN2 Bridge VLAN 20):** `smknuda@net` & `smknuda@net_5G` untuk mode **Hotspot Harian** yang langsung ditangani Captive Portal `RB750Gr3`.
   - **`LAB-KOMPUTER`** (`192.168.50.254`, tipe `ggclink` di `Ether4`): Dual-network Lab + Hotspot `VLAN 20` (saat ini **Offline**; unit lama `F8:6C:E1:77:3B:47` dipindah ke `GGC-08`).
   - **`HUAWEI-01`** (`10.10.10.201`, Ruang Kepsek, tipe `huawei`): PPPoE `SMK_100` (**Online**). *(Catatan: `netctl.py` saat ini memproses otomasi SSID khusus untuk tipe `ggclink`; `HUAWEI-01` dipantau lewat OLT & PPPoE).*

---

## 3. Buku Komando Eksekusi Cepat di `smknuda2`

Saat Beng memberi perintah lewat chat (misal: *"Cek kondisi jaringan"*, *"Ubah semua kelas ke mode ujian"*, atau *"Ganti SSID Ruang 3 & 4"*), jalankan perintah berikut melalui SSH di `smknuda2`:

```bash
cd /home/smknuda2/mikrotik-smk

# A. Audit status live (OLT + PPPoE MikroTik + semua router GGC yang aktif)
python3 tools/netctl.py drift

# B. Cek detail redaman optik Rx Power (dBm) semua ONU di OLT HIOSO
python3 tools/olt_telemetry.py

# C. Ganti Mode Operasi Ruangan:
#    - 'harian' : SSID2 (smknuda@net) ON, SSID1 (RUANG_X) OFF
#    - 'ujian'  : SSID1 (RUANG_X) ON, SSID2 (smknuda@net) OFF (kecuali ditambah --keep-hotspot)
python3 tools/netctl.py mode ujian all           # Dry-run dulu!
python3 tools/netctl.py mode ujian all --apply   # Eksekusi nyata

# D. Ganti Nama SSID / Status ON-OFF / Password secara custom
#    --slot 1 = SSID Utama (WAN1 PPPoE), --slot 2 = SSID Hotspot (VLAN 20)
#    Jika ber-password WPA2, lempar lewat environment variable (--password-env):
NETCTL_PASS="passwordbaru123" python3 tools/netctl.py ssid \
  --slot 1 --name24 "UJIAN_TKJ" --name5 "UJIAN_TKJ_5G" \
  --enable on --password-env NETCTL_PASS GGC-03 GGC-04 --apply

#    Jika Open Wi-Fi (tanpa password), gunakan string kosong atau --open pada mode:
NETCTL_PASS="" python3 tools/netctl.py ssid --slot 1 --enable on --password-env NETCTL_PASS GGC-03 --apply

# E. Standarisasi otomatis jika ada drift SSID/Channel/MTU/Comment PPPoE
python3 tools/netctl.py sync all --apply

# F. Cek atau ubah kebijakan bandwidth Pondok (4_PONDOK)
python3 tools/netctl.py pondok status
python3 tools/netctl.py pondok kbm --apply      # 30M/30M + Burst 45M
python3 tools/netctl.py pondok normal --apply   # 90M/95M

# G. Cek CLI Switch TP-Link TL-SG3210
python3 tools/tplink_cli.py "show interface status"

# H. Cek laporan analitik & log kejadian dari Blackbox SQLite (telemetry.db)
python3 tools/netctl.py telemetry report --hours 24
```

---

## 4. Aturan Pantangan Keras (Wajib Dipatuhi Mus & Agen Mana Pun)

1. **Dalam konteks operasi jaringan/MikroTik (netctl dkk), JANGAN menyentuh server `siakanuda2` (`10.10.11.59`)** — server itu bukan bagian dari jaringan yang dikelola netctl. **REVISI Beng 26 Nov 2026 20:47 WIB:** larangan ini HANYA berlaku untuk urusan MikroTik/jaringan; siakanuda2 adalah server Beng sendiri, Mus TETAP BOLEH mengaksesnya untuk tugas yang Beng perintahkan, dengan perintah eksplisit per tugas.
2. **DILARANG men-disable/menghapus user `SERVER`, `admin`, atau `muse`**, serta dilarang menghapus `/user ssh-keys` di `RB750Gr3` (`10.10.10.1`) maupun `CRS309` (`10.10.10.2`). Akun **`SERVER`** adalah akun WinBox pribadi milik Beng!
3. **DILARANG menghapus atau mempersempit `ADMIN_TRUSTED` & `ether5-CADANGAN` (`10.10.99.0/24`, `10.10.11.1–20`, `10.10.11.74`, `10.10.11.59`)** karena itu adalah jalur utama Tailscale dan jalur IP Statik Darurat Beng di lokasi.
4. **Perhatikan Format Bandwidth RouterOS:** Pada Simple Queue MikroTik, urutan angka `max-limit` dan `limit-at` selalu **`UPLOAD/DOWNLOAD`** (contoh: `80M/150M` berarti Upload `80M`, Download `150M`). Jangan pernah terbalik!
5. **Verifikasi Nyata Sebelum Klaim:** Selalu jalankan pengecekan live (`drift`, `olt_telemetry.py`, atau SSH print) sebelum dan sesudah eksekusi, dan laporkan angka apa adanya secara ringkas kepada Beng.
