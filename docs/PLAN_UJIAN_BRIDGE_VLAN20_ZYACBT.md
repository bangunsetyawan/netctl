# RENCANA FINAL WI-FI RUANG UJIAN ZYACBT — BRIDGE VLAN 20 (`10.10.10.10`)

**Tanggal Disusun:** 2 Desember 2026  
**Status:** Plan Disepakati (Belum Dieksekusi ke Produksi)  
**Target:** 9 Ruang Ujian (`CBT_RUANG_1` s/d `CBT_RUANG_9`), 235+ siswa  
**Server CBT:** ZyaCBT Full Local di `smknuda2` (`http://10.10.10.10`)

---

## 1. Prinsip Arsitektur (Final)

1. **Pakai `Bridge VLAN 20` yang Sudah Teruji:** Tidak perlu membuat `VLAN 30` atau `WAN 3` baru di router ruang agar ONT tetap ringan (cukup 2 WAN aktif).
2. **Pembagian Peran WAN di Setiap Router Ruang:**
   - **`WAN 1 (PPPoE)`:** Khusus jalur pantau & kontrol dari MikroTik (`always dial`, beban trafik klien nol).
   - **`WAN 2 (Bridge VLAN 20)`:** Jalur trafik siswa — seluruh pembagian IP ditangani oleh **DHCP Server `RB750Gr3`** (`172.16.20.0/22`, `1.013` IP).
3. **Kontrol Pusat di `RB750Gr3` (`10.10.10.1`):**
   - **Saat Mode Ujian:** **Hotspot Server di-OFF-kan** (DHCP `172.16.20.x` tetap berjalan normal tanpa halaman login) + **Rule Firewall `#26` di-ON-kan** (`[UJIAN] Blokir Internet Hotspot VLAN 20`). Akses lokal ke `10.10.10.10:80` sudah diizinkan (rule `#22`) dan *unlimited* (`0b_BYPASS_CBT_HOTSPOT`).
   - **Saat Mode Harian:** **Rule `#26` di-OFF-kan** + **Hotspot Server di-ON-kan** kembali.
4. **Dual-Band 1 Nama SSID:** Radio **2.4 GHz & 5 GHz aktif** dengan **nama SSID dan password yang sama** di setiap ruang.
5. **Ruang Non-Ujian Tidak Disentuh:** `HUAWEI-01` (Ruang Kepsek) & `HUAWEI-02` (Lab Fiber Optik) tetap berjalan normal.
6. **Wi-Fi Pengawas:** Direncanakan paling akhir setelah Wi-Fi ruang ujian siswa selesai.

---

## 2. Peta 9 Ruang Ujian, SSID, Password, & Channel

Status baseline live per 2 Desember 2026: **12/12 ONU Online**, seluruh 9 router di bawah ini sudah **`VLAN 20 Bridge: YES`**.

| Ruang | Router | IP Pantau (`WAN 1`) | SSID (2.4G & 5G Sama) | Password (WPA2) | Channel (2.4G / 5G) |
|---|---|---|---|---|---|
| Ruang 1 | `GGC-01` | `10.10.10.101` | `CBT_RUANG_1` | `smknuda1` | `6` / `149` |
| Ruang 2 | `GGC-02` | `10.10.10.102` | `CBT_RUANG_2` | `smknuda2` | `1` / `36` |
| Ruang 3 | `GGC-03` | `10.10.10.103` | `CBT_RUANG_3` | `smknuda3` | `11` / `44` |
| Ruang 4 | `GGC-04` | `10.10.10.104` | `CBT_RUANG_4` | `smknuda4` | `6` / `149` |
| Ruang 5 | `GGC-05` | `10.10.10.105` | `CBT_RUANG_5` | `smknuda5` | `11` / `36` |
| Ruang 6 | `GGC-06` | `10.10.10.106` | `CBT_RUANG_6` | `smknuda6` | `6` / `157` |
| Ruang 7 | `GGC-07` | `10.10.10.107` | `CBT_RUANG_7` | `smknuda7` | `1` / `44` |
| Ruang 8 | `GGC-08` | `10.10.10.108` | `CBT_RUANG_8` | `smknuda8` | `6` / `157` |
| Ruang 9 | `PW-01` | `10.10.10.109` | `CBT_RUANG_9` | `smknuda9` | `11` / `36` |

*(Catatan: `SSID Slot 1 / PPPoE` dipastikan tetap **OFF** selama ujian agar siswa tidak tersambung ke jalur PPPoE.)*

---

## 3. Daftar Langkah Eksekusi Bertahap

### Langkah 1 — Rapikan Data & Skrip Otomasi (Tombol Cepat `Ujian ↔ Harian`)
1. Lengkapi data `PW-01` di `inventory/devices.json` (`room: "Ruang 9"`, target channel `11` / `36`, SSID & password ujian).
2. Perbarui `tools/netctl.py`:
   - `mode ujian`: Pada `GGC-01..08`, tetap gunakan **Slot 2 (`VLAN 20 Bridge`)** dengan SSID `CBT_RUANG_1..8` + password `smknuda1..8` (2.4G & 5G sama, Slot 1 OFF); di `RB750Gr3` otomatis **OFF-kan Hotspot Server** & **ON-kan Rule `#26`**.
   - `mode harian`: Kembalikan Slot 2 ke `smknuda@net` / `smknuda@net_5G` (Open) dan di `RB750Gr3` **OFF-kan Rule `#26`** & **ON-kan Hotspot Server**.
3. Tambahkan perintah ganti SSID/mode pada `tools/pw_tool.py` untuk `PW-01` (termasuk penguncian channel `11` / `36`).

### Langkah 2 — Uji Coba Singkat (2 Router: `GGC-01` & `PW-01`)
1. Aktifkan mode ujian pada `GGC-01` & `PW-01` (Hotspot OFF, Rule `#26` ON).
2. Tes dari HP Android & iPhone:
   - Konek ke `CBT_RUANG_1` (`smknuda1`) & `CBT_RUANG_9` (`smknuda9`) → dapat IP `172.16.20.x`.
   - Buka `http://10.10.10.10` → ZyaCBT terbuka cepat tanpa halaman login Hotspot.
   - Tes Google / WA / YouTube → 100% terblokir, dan cek apakah HP aman (tidak otomatis mental ke paket data).

### Langkah 3 — Terapkan Massal & Gladi Bersih Rollback
1. Jalankan mode ujian untuk seluruh 9 ruang (`GGC-01..08` + `PW-01`).
2. Verifikasi dengan `netctl.py drift` dan `pw_tool.py status PW-01`.
3. Simulasi rollback ke **Mode Harian** (`smknuda@net` + Hotspot ON) dan verifikasi normal kembali.

### Langkah 4 — Rencana Wi-Fi Pengawas *(Selesai Dieksekusi 02 Des 2026 Malam)*
- Diaktifkan pada **5 titik (`GGC-01`, `GGC-03`, `GGC-05`, `GGC-07`, `GGC-08`)** melalui **`Slot 1` `2.4G` (`WAN 1 PPPoE`)**: SSID **`Pengawas`**, WPA2 **`gurukuat`**, `5G` Slot 1 tetap **OFF**, DHCP lokal ONT **`ServerEnable=1`** (`192.168.1.2–254`, DNS `10.10.10.1` & `1.1.1.1`).
- Jalur siswa (`Slot 2` Bridge VLAN 20) tetap terisolasi oleh `bitBind` + `LdarRule5=2`.
- Di `RB750Gr3`, `UJIAN_PPPOE_KELAS` dipersempit ke `10.10.10.11-10.10.10.100`, `.102`, `.104`, `.106`, `.109` (`PW-01` Ruang 9) agar 5 titik `Pengawas` bebas internet.

---

## Status Produksi Terverifikasi (02 Des 2026)

Seluruh **9 ruang ujian (total 235 siswa)** telah aktif, terverifikasi konek Wi-Fi, internet OFF, dan akses `http://10.10.10.10` (ZyaCBT) lancar:

| Ruang | Kelas & Jumlah | Perangkat | Mode Ujian Aktif |
|---|---|---|---|
| R.1 | XII TKR (27) | `GGC-01` (`10.10.10.101`) | Bridge VLAN 20 (`CBT_RUANG_1`) |
| R.2 | XI TKR (26) | `GGC-02` (`10.10.10.102`) | Bridge VLAN 20 (`CBT_RUANG_2`) |
| R.3 | X TKJ (25) | `GGC-03` (`10.10.10.103`) | Bridge VLAN 20 (`CBT_RUANG_3`) |
| R.4 | X AK (27) | `GGC-04` (`10.10.10.104`) | Bridge VLAN 20 (`CBT_RUANG_4`) |
| R.5 | X TKR (27) | `GGC-05` (`10.10.10.105`) | Bridge VLAN 20 (`CBT_RUANG_5`) |
| R.6 | XI TKJ (27) | `GGC-06` (`10.10.10.106`) | Bridge VLAN 20 (`CBT_RUANG_6`) |
| R.7 | XII TKJ (26) | `GGC-07` (`10.10.10.107`) | Bridge VLAN 20 (`CBT_RUANG_7`) |
| R.8 | XII AK (26) | `GGC-08` (`10.10.10.108`) | Bridge VLAN 20 (`CBT_RUANG_8`) |
| R.9 | XI AK (24) | `PW-01` (`10.10.10.109`) | WAN1 PPPoE + DHCP lokal ON (`CBT_RUANG_9`), blokir internet via `UJIAN_PPPOE_KELAS` + Rule #14 |

### Penyesuaian Produksi di `RB750Gr3` (`10.10.10.1`) & `smknuda2` (`10.10.10.10`)
1. **Anti-"Tidak Ada Koneksi Internet" HP/Chromebook:** 12 DNS Static `[UJIAN-PROBE]` mengarah ke `10.10.10.10` + Apache `cbt-connectivity-check.conf` (`/var/www/cbt-probe/`, respon `HTTP 204` / `Success`).
2. **Fallback Cepat HTTP untuk Chromebook/Chrome (Rule `7b2`):** `chain=forward protocol=tcp dst-address=10.10.10.10 dst-port=443 action=reject reject-with=tcp-reset` ditempatkan sebelum Rule `7c` agar Chrome HTTPS-Upgrade tidak menunggu timeout dan langsung jatuh ke `http://10.10.10.10:80`.
3. **Blokir Internet PPPoE Ruang 9 (Rule #14):** `UJIAN_PPPOE_KELAS` diperluas ke `10.10.10.11-10.10.10.109` dan Rule #14 diaktifkan (ikut otomatis di-toggle di `tools/netctl.py` saat `mode ujian` / `mode harian`).
