# BRIEF & LAPORAN UPDATE JARINGAN SMK NU DARUSSALAM
## Migrasi Mode Ujian ke Dual-WAN PPPoE (`GGC-01..08`) & Optimasi ZyaCBT

- **Tanggal Eksekusi:** Kamis, 03 Desember 2026 (`09:05–09:36 WIB`, jeda Istirahat ASAS Ganjil 2026/2027)
- **Lokasi / Mandor:** SMK NU Darussalam — Bangun Setyawan (**Beng**)
- **Status Akhir:** **TERVERIFIKASI LIVE & PRODUKSI STABIL** (Baris 2 `09:30–11:00` berjalan lancar; siap lanjut Baris 3 `11:00–12:30` Kelas X Ruang 3–9)

---

## 1. Latar Belakang & Tujuan Perubahan

Pada arsitektur sebelumnya (`Bridge VLAN 20` untuk `CBT_RUANG_1..8`), seluruh HP siswa melewati satu broadcast domain L2 menuju DHCP server `br-hotspot-vlan20` di `RB750Gr3`. Untuk mempercepat perolehan IP (1-hop DHCP langsung dari router ruangan), mengisolasi broadcast antar-ruang, serta memisahkan jalur siswa dan jalur `Pengawas` secara bersih hingga level IP gateway:

1. **Armada `GGC-01..08` (Ruang 1–8)** dimigrasikan dari `WAN2 Bridge VLAN 20` menjadi **Dual-WAN Route PPPoE untagged**:
   - **WAN1 (`GGC-01..08` → `10.10.10.101–.108`):** Khusus manajemen router & Wi-Fi `Pengawas` (bebas internet).
   - **WAN2 (`ujian1..ujian8` → `10.10.10.41–.48`):** Khusus `CBT_RUANG_1..8` (2.4G & 5G, DHCP lokal `192.168.1.x`, internet diblokir total, fokus ke ZyaCBT `10.10.10.10`).
2. **Ruang 9 (`PW-01` → `10.10.10.109`)** tetap menggunakan arsitektur PPPoE + DHCP lokal (`192.168.1.2..100`) dan termasuk dalam daftar blokir `UJIAN_PPPOE_KELAS`.
3. **Probe Konektivitas & DNS** diperluas agar HP Android/iOS/Chromebook tidak memunculkan peringatan *"Tidak ada koneksi internet"* dan tidak otomatis pindah ke data seluler.

---

## 2. Ringkasan Perubahan Teknis

### A. MikroTik Core Router `RB750Gr3` (`10.10.10.1`)
1. **Multi-Session PPPoE per Host:**
   - `/interface/pppoe-server/server/set [find service-name=service_pppoesmknuda] one-session-per-host=no`
   - Mengizinkan setiap ONT GGC-Link mendial 2 sesi PPPoE bersamaan (`GGC-0x` & `ujianX`) dengan virtual WAN MAC berbeda.
2. **Penyelarasan Secret `ujian1`–`ujian9`:**
   - Seluruh secret `ujian1`–`ujian9` (`10.10.10.41`–`10.10.10.49`) diseragamkan ke `profile=SMK_50`.
3. **Pembersihan Address-List `UJIAN_PPPOE_KELAS`:**
   - Dihapus: `10.10.10.102`, `10.10.10.104`, `10.10.10.106`.
   - Aktif sekarang: **`10.10.10.11–10.10.10.100`** (mencakup `ujian1`–`ujian9`) + **`10.10.10.109`** (`PW-01`).
   - Seluruh IP manajemen & `Pengawas` (`GGC-01..08` = `.101`–`.108`) kini bersih di luar daftar blokir.
4. **Force DNS NAT (`#7` & `#8`):**
   - Diarahkan ke `src-address-list=UJIAN_PPPOE_KELAS` (`[UJIAN] Force DNS PPPoE Kelas UDP/TCP` → redirect port `53` ke `RB750Gr3`).
5. **Perluasan DNS Static `[UJIAN-PROBE]` → `10.10.10.10` (`ttl=1m`):**
   - Ditambahkan 7 domain vendor HP (MIUI, Vivo, OPPO/Realme, Huawei/Honor, Samsung, Apple, MSFT, Firefox) sehingga total menjadi **19 domain probe**.
6. **Firewall Filter Ujian:**
   - **AKTIF:**
     - `10a. [UJIAN] Fast-Reject DoT 853 (Fallback DNS 53)` (`action=reject`)
     - `10. [UJIAN] Blokir Internet Hotspot VLAN 20` (`action=drop`)
     - `11. [UJIAN] Blokir Internet PPPoE Kelas` (`src-address-list=UJIAN_PPPOE_KELAS`, `action=drop`)
   - **DISABLED (JANGAN DIAKTIFKAN):**
     - `10b` (Fast-Reject QUIC UDP 443) & `10c` (Fast-Reject HTTPS TCP 443 `reject-with=tcp-reset`).

> **Catatan Insiden & Pelajaran Kritis (`Rule 10c`):**
> Saat `Rule 10c` (`TCP 443 reject-with=tcp-reset`) diaktifkan pada ~200 HP siswa, aplikasi background HP langsung melakukan *retry storm* (**2,28 juta paket dalam 4 menit**) yang membuat CPU `RB750Gr3` melonjak ke **98%**. Begitu `10b` & `10c` di-disable (menyisakan `10a` DoT 853 + `11.` Drop), CPU langsung turun ke **8%** dan stabil di kisaran **8–21%**. **Aturan baku:** jangan pernah memasang `action=reject reject-with=tcp-reset` pada traffic outbound massal port `443` di `RB750Gr3`.

### B. Server `smknuda2` (`zyacbt-web` Apache2 — `10.10.10.10`)
- File `/etc/apache2/conf-available/cbt-connectivity-check.conf` ditambahkan alias:
  - `Alias /success.txt /var/www/cbt-probe/win_ncsi.txt`
  - `Alias /canonical.html /var/www/cbt-probe/ios_success.html`
- Reloaded via `apache2ctl graceful`. Terverifikasi `HTTP 204` (`/generate_204`) dan `HTTP 200` (`/success.txt`).

### C. Armada Router Ruangan `GGC-01..08` (`10.10.10.101`–`10.10.10.108`)
Dikonfigurasi serentak pada seluruh 8 ONT GGC-Link G680L-XPON (diikuti reboot):
- **WAN2:** Bridge VLAN 20 lama dihapus, diganti **Route PPPoE untagged** (`ujian1`–`ujian8`, `AuthType=PAP,CHAP,MS-CHAP`, `ServList=1/INTERNET`, `IsNAT=1`, `MTU=1492`, port binding `bitBind=000001000100` → `SSID2` + `SSID6`).
- **DHCP Lokal ONT:** `ServerEnable=1`, `LdarRule5=0` (sebelumnya `2` untuk Bridge VLAN 20), `DNSServer1=10.10.10.1`.
- **Wi-Fi Siswa (`WLAN2` 2.4G & `WLAN6` 5G):** `CBT_RUANG_1`–`CBT_RUANG_8`, WPA2 (`11i`), `max=32`, client isolation `vapiso=1`.
- **Wi-Fi Pengawas (`WLAN1` 2.4G, WAN1):** Tetap ON di `GGC-01`, `GGC-03`, `GGC-05`, `GGC-07`, `GGC-08` (ber-internet); OFF di `GGC-02`, `GGC-04`, `GGC-06`.

### D. Router Ruang 9 `PW-01` (`10.10.10.109`)
- Sempat mengalami hang WebUI pada `09:23 WIB`, pulih total setelah restart fisik pada `09:25 WIB`.
- Berjalan pada WAN1 PPPoE `PW-01` (`10.10.10.109`, masuk `UJIAN_PPPOE_KELAS`), DHCP lokal ON (`192.168.1.2..100`), SSID `CBT_RUANG_9` (2.4G & 5G, WPA2 `smknuda9`, `max=32`).

---

## 3. Hasil Verifikasi Live (09:29–10:17 WIB)

| Parameter | Hasil Verifikasi Live | Status |
|---|---|---|
| Sesi PPPoE Aktif | **17/17 UP** (`GGC-01..08`, `ujian1..8`, `PW-01`) | OK |
| Uji Beban & Pemisahan Jalur (saat dibuka sesaat 09:29) | `ether1-WAN` tembus **102,0 Mbps**; `ujian1..8` & `PW-01` bawa 200–940 MB (0 drop/error); `GGC-01..08` hanya ~1–2 MB | OK |
| Isolasi Internet (setelah dikunci 09:30 + flush connections) | **0 koneksi bocor** dari `10.10.10.41–49` & `.109` ke luar | OK |
| Resource `RB750Gr3` (10:13 WIB) | CPU **21%** (8% pasca-disable `10c`), RAM free **174,2 / 256 MiB** | OK |
| Server ZyaCBT `10.10.10.10` (10:13 WIB) | `HTTP 200` dalam **9,6 ms**, load `1.55`, RAM terpakai `1.8 / 7.7 GiB` | OK |
| Transparansi Audit Ruang via `user_log` | IP gateway tiap ruang tercatat jelas (`.41`–`.48`, `.109`); jalur menyimpang (`10.10.11.126` Ruijie Kantor & `10.10.10.107` Pengawas R7) langsung terdeteksi per username & ruang | OK |

---

## 4. Peta IP Jalur Ujian (Referensi Cepat Audit)

| Ruang | Router | IP Manajemen / Pengawas (Internet ON) | IP Jalur Siswa (Internet BLOCKED) | SSID Siswa |
|---|---|---|---|---|
| Ruang 1 | `GGC-01` | `10.10.10.101` (`Pengawas` ON) | `10.10.10.41` (`ujian1`) | `CBT_RUANG_1` |
| Ruang 2 | `GGC-02` | `10.10.10.102` | `10.10.10.42` (`ujian2`) | `CBT_RUANG_2` |
| Ruang 3 | `GGC-03` | `10.10.10.103` (`Pengawas` ON) | `10.10.10.43` (`ujian3`) | `CBT_RUANG_3` |
| Ruang 4 | `GGC-04` | `10.10.10.104` | `10.10.10.44` (`ujian4`) | `CBT_RUANG_4` |
| Ruang 5 | `GGC-05` | `10.10.10.105` (`Pengawas` ON) | `10.10.10.45` (`ujian5`) | `CBT_RUANG_5` |
| Ruang 6 | `GGC-06` | `10.10.10.106` | `10.10.10.46` (`ujian6`) | `CBT_RUANG_6` |
| Ruang 7 | `GGC-07` | `10.10.10.107` (`Pengawas` ON) | `10.10.10.47` (`ujian7`) | `CBT_RUANG_7` |
| Ruang 8 | `GGC-08` | `10.10.10.108` (`Pengawas` ON) | `10.10.10.48` (`ujian8`) | `CBT_RUANG_8` |
| Ruang 9 | `PW-01` | — | `10.10.10.109` (`PW-01`) | `CBT_RUANG_9` |

---

## 5. SOP Rollback ke Mode Harian (Pasca-Ujian)

Jalankan **hanya setelah seluruh sesi ujian selesai** atas perintah Beng:
1. **`GGC-01..08`:** Hapus WAN2 Route PPPoE (`ujian1..8`), buat kembali WAN2 Bridge VLAN 20, kembalikan DHCP lokal (`LdarRule5=2`, `ServerEnable=0`), matikan `Pengawas` (`WLAN1`), dan jalankan `python3 tools/netctl.py mode harian all --apply` (`smknuda@net` & `smknuda@net_5G` OPEN).
2. **`PW-01`:** Jalankan `python3 tools/pw_tool.py mode harian PW-01 --apply`.
3. **`RB750Gr3`:**
   - Disable/hapus rule `10a`, `10b`, `10c` (dan biarkan `netctl.py mode harian` menonaktifkan rule `10.`, `11.`, DNS Probe, serta mengaktifkan kembali Hotspot `hs-smknuda`).
   - Kembalikan `one-session-per-host=yes` pada PPPoE server `service_pppoesmknuda`.
   - Verifikasi `python3 tools/netctl.py drift` dan uji login `smknuda@net`.
