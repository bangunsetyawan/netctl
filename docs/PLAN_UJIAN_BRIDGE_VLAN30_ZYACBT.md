# RENCANA ARSITEKTUR MODE UJIAN — BRIDGE VLAN 30 + ZYACBT (`10.10.10.10`)

> **SUPERSEDED (2 Desember 2026):** Draf `VLAN 30` ini digantikan oleh rencana final yang lebih ringan dan sudah teruji di [`docs/PLAN_UJIAN_BRIDGE_VLAN20_ZYACBT.md`](./PLAN_UJIAN_BRIDGE_VLAN20_ZYACBT.md) (memanfaatkan `Bridge VLAN 20` yang sudah ada tanpa menambah `WAN 3`).

**Tanggal Disusun:** 1 Desember 2026  
**Status:** Arsip / Digantikan oleh Plan VLAN 20  
**Target Peserta:** 235+ siswa (9 Ruang Ujian: `RUANG_1` s/d `RUANG_9`)  
**Server CBT:** ZyaCBT di `smknuda2` (`http://10.10.10.10`) — LAN only, tanpa internet

---

## 1. Tujuan & Prinsip Desain

1. **Hotspot Harian (`VLAN 20` / `smknuda@net`) tetap utuh:** Tidak ada perubahan konfigurasi Hotspot atau VLAN 20 di MikroTik maupun di ONT/router.
2. **Isolasi Total Saat Ujian:** Jalur ujian dipisahkan ke **`VLAN 30`** khusus bridge tanpa Captive Portal dan tanpa akses internet (`ether1-WAN` diblokir permanen di `VLAN 30`). Saat ujian berlangsung, **`VLAN 20` / Hotspot di MikroTik di-disable sementara** agar 0% risiko kebocoran IP/internet dari SSID lama yang tersimpan di HP siswa.
3. **Monitoring PPPoE Tetap Jalan:** **`WAN 1` (PPPoE)** di setiap router (`GGC-01..08`, `PW-01`, `PW-02`) **tetap aktif selalu** sebagai jalur manajemen/checking (`10.10.10.101–111`, `netctl.py`, `pw_tool.py`, ping).
4. **Akses Langsung IP `10.10.10.10`:** Siswa mengakses `http://10.10.10.10` langsung (menghindari masalah Private DNS / DoT / DoH HP siswa jika memakai domain).
5. **Single SSID per Ruang:** Di setiap router, **SSID 3 (2.4G)** dan **SSID 7/8 (5G)** diberi **nama yang sama** (`RUANG_1` s/d `RUANG_9`), tanpa batas ketat 15 klien di 2.4G (biarkan limit normal ~30–32) agar tidak ada HP siswa yang ditolak.

---

## 2. Alokasi IP, Subnet & IP Pool (Kapasitas 235+ Siswa)

> **Kenapa bukan `/24`?**  
> Subnet `/24` hanya menyediakan ~245 IP usable — terlalu mepet untuk 235+ siswa karena adanya HP cadangan, pengawas, serta fitur *Randomized MAC* pada HP siswa yang bisa menghabiskan 2–3 lease per perangkat.

| Parameter | Nilai Rekomendasi | Keterangan |
|---|---|---|
| **VLAN ID** | `30` (`vlan30-ujian`) | Terpisah dari `VLAN 1` (PPPoE/Mgmt) & `VLAN 20` (Hotspot) |
| **Network CIDR** | **`172.16.32.0/22`** (`255.255.252.0`) | Blok `/22` valid (`172.16.32.0` – `172.16.35.255`), bebas bentrok |
| **Gateway & IP MikroTik** | **`172.16.32.1/22`** | Dipasang di `vlan30-ujian` (atau `br-ujian-vlan30`) |
| **IP Pool (`pool_UJIAN`)** | **`172.16.32.10 – 172.16.35.254`** | **1.013 IP usable** (>4× lipat jumlah 235 siswa) |
| **DNS Server (DHCP)** | **`172.16.32.1`** | DNS MikroTik (`allow-remote-requests=yes`) |
| **DHCP Lease Time** | **`1h` (atau `2h`)** | Cepat membebaskan IP jika siswa ganti HP / MAC acak |
| **Hotspot Server** | **TIDAK ADA** | Murni DHCP + Firewall; jumlah HP dipantau via *DHCP Leases* |

*(Alternatif lebih kecil jika hanya butuh 501 IP: `172.16.30.0/23`, gateway `172.16.30.1/23`, pool `172.16.30.10–172.16.31.254`. Namun **`172.16.32.0/22` (1.013 IP)** lebih direkomendasikan dan seragam ukurannya dengan `VLAN 20`.)*

---

## 3. Rencana Konfigurasi Per Lapisan

### A. MikroTik Core `RB750Gr3` (`10.10.10.1`)
1. **Interface VLAN:** Tambah `vlan30-ujian` (`vlan-id=30`) pada `ether2-PPPOE` (dan `Ether4` via bridge `br-ujian-vlan30` jika Lab Komputer ikut).
2. **IP Address & Pool:** `172.16.32.1/22` + pool `pool_UJIAN` (`172.16.32.10-172.16.35.254`).
3. **DHCP Server (`dhcp-ujian`):** `interface=vlan30-ujian`, `address-pool=pool_UJIAN`, `lease-time=1h`, network `172.16.32.0/22` (`gateway=172.16.32.1`, `dns-server=172.16.32.1`).
4. **Firewall Filter (Permanen khusus `VLAN 30`):**
   - `accept` ke `10.10.10.10` TCP port `80` (sudah tercakup rule `#22`).
   - `drop` ke `PRIVATE_SMK_PROTECTED` & `192.168.2.0/24` (Pondok).
   - `drop` (atau `reject`) `in-interface=vlan30-ujian out-interface=ether1-WAN` — blokir internet permanen di VLAN 30 tanpa perlu on/off manual.
5. **Simple Queue Bypass:** Tambah `0c_BYPASS_CBT_UJIAN` (`target=172.16.32.0/22`, `dst=10.10.10.10/32`, `max-limit=0/0`) agar trafik ke ZyaCBT *wire-speed* LAN.
6. **Saat Jam Ujian Berlangsung:** Disable sementara `vlan20-hotspot` / Hotspot Server agar tidak ada celah koneksi lewat SSID `smknuda@net`.

### B. Switch Distribusi `TP-Link TL-SG3210` (`10.10.10.3`)
- Tambah `VLAN 30` (`UJIAN_SMK`) sebagai **Tagged** di:
  - `Gi1/0/1` (`UPLINK-MIKROTIK`)
  - `Gi1/0/2` (`OLT-PON2`)
  - `Gi1/0/3` (`OLT-PON1`)

### C. Router / ONT Ruangan (`GGC-01..08`, `PW-01`, `PW-02`)
1. Buat **WAN 3** bertipe **Bridge**, **`VLAN ID = 30`**.
2. Ikat WAN 3 ke **SSID 3 (2.4G)** dan **SSID 7 / SSID 8 (5G)** (lepas centang SSID tersebut dari WAN 1 PPPoE terlebih dahulu karena 1 SSID hanya bisa diikat ke 1 WAN).
3. Beri nama sama pada 2.4G & 5G per ruang (`RUANG_1` s/d `RUANG_9`), `Security` sesuai keputusan (Open atau WPA2).
4. **Switching Mode:**
   - **Mode Ujian:** Slot 2 (`smknuda@net`, VLAN 20) **OFF**, Slot 3 (`RUANG_X`, VLAN 30) **ON**.
   - **Mode Harian:** Slot 3 (`RUANG_X`, VLAN 30) **OFF**, Slot 2 (`smknuda@net`, VLAN 20) **ON**.
   - **Verifikasi Wajib:** Pastikan `Enable=0` benar-benar diterapkan di 2.4G dan **terutama 5G** (radio 5G butuh jeda apply >5 detik) lewat `netctl.py drift` & `pw_tool.py status`.

---

## 4. Rencana Uji Coba Sebelum Massal
1. Terapkan `VLAN 30` di MikroTik & TP-Link (VLAN 20 tetap tidak diubah).
2. Uji coba di **1 unit `GGC`** + **1 unit `PW` (`PW-01` / `PW-02`)**.
3. Tes dari HP siswa (Android & iOS):
   - Konek ke SSID Slot 3 → pastikan dapat IP `172.16.32.x`, gateway `172.16.32.1`.
   - Buka `http://10.10.10.10` → pastikan ZyaCBT terbuka cepat.
   - Tes buka Google / WA / YouTube → pastikan 100% terblokir.
   - Cek reaksi HP (apakah menolak WiFi tanpa internet atau perlu spoof connectivity check).
4. Baru setelah lolos uji 2 unit, replikasi ke seluruh 9 ruang dan tambahkan dukungan mode VLAN 30 ke `netctl.py` / `pw_tool.py`.
