# Laporan Eksekusi & Blueprint Lanjutan — Jaringan SMK NU Darussalam (Hotspot VLAN 20 & Optimasi QoS)

**Tanggal Eksekusi:** Minggu Malam, 22 November 2026 (Selesai Pukul 23:55 WIB)  
**Penanggung Jawab:** Bangun Setyawan (**Beng**)  
**Backup Konfigurasi Final RB750Gr3:** [export_22nov2026_step18_final_ggc05.rsc](file:///home/nomena/projects/mikrotik-smk/export_22nov2026_step18_final_ggc05.rsc)  
**Backup Pre-Hotspot RB750Gr3:** [export_22nov2026_step13_pre_hotspot_vlan20.rsc](file:///home/nomena/projects/mikrotik-smk/export_22nov2026_step13_pre_hotspot_vlan20.rsc)  
**Backup Pre-VLAN20 TP-Link TL-SG3210:** [tplink_pre_vlan20.txt](file:///home/nomena/projects/mikrotik-smk/tplink_pre_vlan20.txt)  

---

## 1. Arsitektur Inti yang Sudah Aktif (Live Production)

### A. MikroTik Utama RB750Gr3 (`10.10.10.1` — RouterOS v7.25)
1. **Topologi Interface Hotspot `VLAN 20`:**
   - `vlan20-hotspot` (`vlan-id=20` di atas `ether2-PPPOE` → menuju CRS309, TP-Link TL-SG3210, dan OLT HIOSO).
   - `vlan20-lab` (`vlan-id=20` di atas `Ether4` → menuju Router GGC-Link Lab Komputer).
   - **`br-hotspot-vlan20`** (Bridge khusus yang menyatukan `vlan20-hotspot` dan `vlan20-lab` tanpa menyentuh trafik L3/PPPoE `ether2-PPPOE`).
2. **IP, DHCP, & Captive Portal Hotspot (`hs-smknuda`):**
   - **Gateway & Subnet:** `172.16.20.1/22` (`172.16.20.1` – `172.16.23.254`, kapasitas **1.012 IP**).
   - **DHCP Server:** `dhcp-hotspot` di `br-hotspot-vlan20` (`pool_HOTSPOT`: `172.16.20.10-172.16.23.254`, `lease-time=1h`, `dns-server=172.16.20.1`, `domain=smknuda.net`).
   - **Strategi Anti-Gagal Captive Portal (Kebal DNS Pribadi Android 10+ & DoH Chrome):**
     - `dns-name=""` (dikosongkan di `hsprof-smknuda` agar redirect otomatis langsung menuju IP **`http://172.16.20.1/login`** tanpa butuh DNS lookup).
     - **DNS Static Berlapis (`/ip dns static`) + Force DNS Port 53 (`UDP/TCP`) di `br-hotspot-vlan20`:**
       - `smknuda.net` → `172.16.20.1`
       - `www.smknuda.net` → `172.16.20.1`
       - `login.wifi` → `172.16.20.1`
       - `login.smk` → `172.16.20.1`
   - **Autentikasi 1-Click Trial + Cookie Roaming:**
     - `login-by=cookie,http-chap,trial` | `trial-uptime-limit=4h` | `trial-uptime-reset=1m` | `http-cookie-lifetime=6h`.
     - `install-hotspot-queue=no` | `address-pool=none` (0 dynamic simple queue per siswa, bebas ARP poison).
     - Akun guru/staf yang sudah disiapkan: user **`guru`** / pass **`smknuda`**.
3. **Portal HTML Super-Ringan (`flash/hotspot-smknuda/` — Tersimpan di `/home/nomena/projects/mikrotik-smk/hotspot-smknuda/`):**
   - Tema terang/wajar (`#f2f4f7`), kompatibel penuh Android 7/8 hingga Android 14, ukuran `login.html` hanya `3.1 KB`.
   - Susunan: Header hijau tegas **`SMK NU DARUSSALAM`** → **`Selamat Datang di smknuda@net (Jaringan Hotspot Internet Sekolah)`** → **"Klik Lanjutkan untuk akses internet"** → Tombol hijau **`Lanjutkan`** + opsi lipat **Login Akun Guru / Staf**.
   - Lengkap seluruh 10 file wajib MikroTik (`login.html`, `status.html`, `logout.html`, `alogin.html`, `error.html`, `rlogin.html`, `redirect.html`, `radvert.html`, `errors.txt`, `md5.js`).
4. **Firewall Isolasi Keamanan Hotspot:**
   - **Rule INPUT (`2b`):** Mengizinkan port `80` dan `64872-64875` (`TCP`) di `br-hotspot-vlan20` ke `172.16.20.1` agar Captive Portal tidak terblokir oleh rule drop manajemen.
   - **Rule FORWARD (`8`):** Memblokir penuh (`action=drop`) seluruh trafik dari `br-hotspot-vlan20` menuju `PRIVATE_SMK_PROTECTED`:
     - `10.10.10.0/23` (Server `siakanuda2`, `smknuda2`, OLT, Switch, Router Kelas)
     - `192.168.1.0/24` (Modem/ONT ISP)
     - `192.168.2.0/24` (Jaringan Pondok)
     - `192.168.50.0/24` (PC Lab Komputer)
5. **Manajemen Bandwidth (`Simple Queues` + `fq-codel-pppoe` + Scheduler Pondok):**
   - **`5_HOTSPOT_SMK`:** `target=172.16.20.0/22`, `parent=TOTAL_TRAFIC`, `priority=5/5`, `queue=fq-codel-pppoe/fq-codel-pppoe`, `limit-at=20M/30M`, `max-limit=80M/120M`.
   - **Seluruh 6 PPPoE Aktif (`GGC-03`, `GGC-04`, `GGC-05`, `GGC-06`, `KANTOR-SMK`, `smknudanet7`):** 100% menggunakan `fq-codel-pppoe` di bawah parent `2_SMK_PPPOE` (`0` packet drops).
   - **Scheduler Otomatis `4_PONDOK` (`192.168.2.0/24`):**
     - `PONDOK_PAGI_LIMIT` (`06:30:00 WIB`, interval `1d`): Turun ke **`30M/30M`** dengan Burst **`45M/45M`** (`threshold=25M/25M`, `time=20s/20s`) selama jam KBM sekolah.
     - `PONDOK_SIANG_NORMAL` (`12:30:00 WIB`, interval `1d`): Kembali normal ke **`90M/95M`** tanpa burst.

---

### B. Switch Manageable TP-Link TL-SG3210 (`10.10.10.3`)
- **Catatan Penting Login CLI:** User `beng` (`beng99123`) setelah `enable` wajib menjalankan perintah **`enable-admin`** (tanpa password) agar naik ke level `admin` penuh dan bisa menyimpan konfigurasi (`copy running-config startup-config`).
- **Konfigurasi `VLAN 20` (`HOTSPOT_SMK`) Saat Ini (Sudah Tersimpan Permanen di NVRAM):**
  - **`Gi1/0/1`** (Trunk dari CRS309 / RB750Gr3): `VLAN 1 Untagged (PVID 1)` + **`VLAN 20 Tagged`**
  - **`Gi1/0/2`** (Uplink ke OLT HIOSO `GE1`): `VLAN 1 Untagged (PVID 1)` + **`VLAN 20 Tagged`**
  - **`Gi1/0/4`** (Kabel LAN ke `GGC-05` di Ruang Server): `VLAN 1 Untagged (PVID 1)` + **`VLAN 20 Tagged`**
  - Seluruh port `Gi1/0/1` s/d `Gi1/0/10` tetap `PVID = 1` (`VLAN 1 Untagged`).

---

## 2. Peta Lengkap Status Router & ONU Saat Ini

| Unit / Lokasi | Port OLT / Switch | IP Manajemen (PPPoE / Static) | Status Radio & SSID Aktif (`VLAN 20` / `WAN1`) | Catatan Teknis |
|---|---|---|---|---|
| **`GGC-03`** (Ruang 3) | OLT `0/1/2:2` (`-23.19 dBm`) | **`10.10.10.103:8080`** (`SMK_50`) | `SSID2`: **`smknuda@net`** (Ch 1, Max 20) & **`smknuda@net_5G`** (Ch 44, Max 32) **ON**<br>`SSID1` (`RUANG_3`): **OFF** | Siap uji lapangan besok pagi. |
| **`GGC-04`** (Ruang 4) | OLT `0/1/2:5` (`-15.62 dBm`) | **`10.10.10.104:8080`** (`SMK_50`) | `SSID2`: **`smknuda@net`** (Ch 6, Max 20) & **`smknuda@net_5G`** (Ch 149, Max 32) **ON**<br>`SSID1` (`RUANG_4`): **OFF** | Siap uji lapangan besok pagi. |
| **`GGC-05`** (Sementara di R.Server, Siap Pindah ke Ruang 5) | TP-Link `Gi1/0/4` (LAN1)<br>*(Terdaftar di OLT `0/1/2:4`)* | **`10.10.10.105:80`** (`SMK_50`) | `SSID2`: **`smknuda@net`** (Ch 6, Max 20) & **`smknuda@net_5G`** (Ch 149, Max 32) **ON**<br>`SSID1` (`RUANG_5` & `RUANG_5_5G`, pass `smknuda12345`): **OFF** | Eks-`ujian4`. Kapan saja dipindah ke FO Ruang 5 langsung konek otomatis ke OLT `0/1/2:4`. |
| **`GGC-06`** (Ruang 6) | OLT `0/1/2:1` (`-17.93 dBm`) | **`10.10.10.106:8080`** (`SMK_50`) | `SSID2`: **`smknuda@net`** (Ch 11, Max 20) & **`smknuda@net_5G`** (Ch 157, Max 32) **ON**<br>`SSID1` (`RUANG_6`): **OFF** | Siap uji lapangan besok pagi. |
| **Lab Komputer** (GGC-Link Ethernet WAN) | RB750Gr3 `Ether4`<br>*(Eks-OLT `0/1/2:6`)* | **`192.168.50.254:80`** (Static DHCP Lease) | **Dual-Network:**<br>• `WAN2` (`VLAN 20`): **`smknuda@net`** (Ch 1) & **`smknuda@net_5G`** (Ch 36) **ON**<br>• `WAN1` (`192.168.50.0/24`): **`LAB Komputer_5G`** + `LAN2–4` (Switch PC Lab) **ON**<br>• `SSID1` 2.4G (`LAB Komputer`): **OFF** | PC Lab & Wi-Fi 5G Lab tetap di jalur ujian/lab, sedangkan HP siswa masuk ke Hotspot `VLAN 20`. |
| **`KANTOR-SMK`** (Ruang Kantor Guru) | OLT `0/1/2:7` (`-20.76 dBm`) | **`10.10.10.110:8080`** (`SMK_100`) | `SSID1`: **`Kantor-SMK`** (2.4G Ch 11 `80%` & 5G Ch 153 `40MHz`, pass: `guruhebat`) **ON** | Eks-`smknudanet1`. Jalur khusus guru `100M/100M` burst `150M/150M` (`fq-codel-pppoe`). |
| **Huawei Ruang Kepsek** (`HUAWEI-01` / `smknudanet7`) | OLT `0/1/2:9` (`-16.51 dBm`) | **`10.10.10.39`** (`SMK_50`) | Masih pakai user PPPoE `smknudanet7` (sudah di-upgrade ke profil `SMK_50` `fq-codel-pppoe`). | WAN HTTP terkunci firewall Huawei. Besok dibuka langsung via Wi-Fi lokal `192.168.100.1`. |
| **`GGC-02`** (Ruang 2) & Unit **`0/1/2:8`** | OLT `0/1/2:3` & `0/1/2:8` | **`10.10.10.102`** (Down / Hang) | Indikator menyala tapi PON *Down / Stuck* (gejala klasik elco adaptor 12V kering / *ripple* pada board refurbish ZTE). | Besok cek fisik & ganti adaptor 12V 1.5A/2A yang sehat. |
| **`BDCOM-01` & `BDCOM-02`** | OLT `0/1/2:10` & `0/1/2:11` (`Up`) | Pure L2 Bridge ONU | Di belakang `BDCOM-02` terdeteksi `TL-WR840N` (`90:9A:4A:6F:8A:C9`, IP DHCP `10.10.11.100`). | Siap dipasangi router sekunder mode AP di `VLAN 20`. |
| **Outdoor `CPE220 v2.0`** | TP-Link `Gi1/0/6` (via RB941) | **`10.10.10.5:80`** (`admin` / `SMK12399`) | **Belum Diubah:** Mode AP, SSID `Lab. Fiber Optik` (`tkjsmknuda`), Ch 11, TxPower `6 dBm` (4d13h `0` client). | Besok setelah diarahkan ke halaman/lapangan, disetel ke `smknuda@net` (`VLAN 20`). |

---

## 3. Daftar Tugas & Panduan Eksekusi Besok di Sekolah

### Langkah 1 — Uji Lapangan Hotspot `VLAN 20` (`smknuda@net` & `smknuda@net_5G`)
1. Sambungkan HP ke **`smknuda@net`** (2.4GHz) dan **`smknuda@net_5G`** (5GHz) di Ruang 3, Ruang 4, Ruang 6, Ruang Server, dan Lab Komputer.
2. Pastikan langsung muncul halaman login **`SMK NU DARUSSALAM — smknuda@net`** (`http://172.16.20.1/login` atau ketik `smknuda.net`) dan klik **`Lanjutkan`**.
3. Tes jalan kaki pindah ruangan (Ruang 3 → Ruang 4 → Ruang 6 → Lab): pastikan internet tidak putus dan **tidak minta login ulang**.
4. Matikan Tailscale di HP, lalu coba buka `http://10.10.10.1`, `http://10.10.10.4`, `http://192.168.1.1`, dan `http://192.168.50.254` — pastikan semuanya **terblokir rapat**.

### Langkah 2 — Eksekusi Cepat Saat `GGC-02` & Router Kelas Lain Menyala
Begitu `GGC-02` (`10.10.10.102`) atau router GGC-Link lainnya hidup setelah cek adaptor besok, cukup jalankan 2 baris perintah ini dari `nomena`:
```bash
python3 /home/nomena/projects/mikrotik-smk/ggc_vlan20_helper.py 10.10.10.102 apply
python3 /home/nomena/projects/mikrotik-smk/ggc_vlan20_helper.py 10.10.10.102 disable_ssid1
```

### Langkah 3 — Buka Akses Huawei Ruang Kepsek (`smknudanet7` → `HUAWEI-01`)
1. Sambungkan HP/laptop langsung ke Wi-Fi Huawei Ruang Kepsek → buka `http://192.168.100.1` (`telecomadmin` / `admintelecom` atau `admin` / `admin`).
2. Masuk ke **Security → Ont Access Control List (WAN Access Control)** → centang **Enable HTTP WAN Access**.
3. Ubah PPPoE username dari `smknudanet7` ke **`HUAWEI-01`** (password: `smknuda`) agar mendapat IP statis `10.10.10.201`, dan set DNS LAN ke `10.10.10.1, 1.1.1.1`.

### Langkah 4 — Aktivasi Outdoor `CPE220` (`10.10.10.5`) & Stok Router Sekunder
1. **CPE220 (`10.10.10.5`):** Setelah posisi antena menghadap halaman/lapangan, tambahkan `VLAN 20 Tagged` di port TP-Link `Gi1/0/6`, ubah SSID CPE220 ke `smknuda@net` (`Open`, `Client Isolation ON`, `VLAN 20`, `TxPower 18–20 dBm`, `Distance 0.2 km`).
2. **Stok Router (`1x Ruijie RG-EW1200`, `2x Archer C54`, `1x Tenda AC6`, `3x TL-WR840N`):**
   - Setel sebagai **Access Point Mode (DHCP Server OFF)** dengan SSID `smknuda@net` & `smknuda@net_5G` (Open).
   - Colokkan ke belakang **ONU Bridge `BDCOM-01` / `BDCOM-02`** (setelah port LAN BDCOM di-set untagged `VLAN 20` di OLT) atau ke port `LAN2–4` GGC-Link yang di-bind ke `WAN2 (VLAN 20)`.
