# Log Audit, Progres Optimasi & Rencana Lanjutan Jaringan SMK NU Darussalam
**Tanggal & Waktu Simpan:** 21 November 2026, 21:05 WIB  
**Operator:** Bangun Setyawan (Beng) — Remote via Tailscale (`nomena` → `smknuda2` `10.10.11.74`)  
**Status Akhir Sesi 1:** ✅ **100% ONLINE, ZERO DOWNTIME** (4 perangkat inti + 7 sesi PPPoE aktif normal)  
**Denah Terbaru:** [denah_topologi_pon_smknuda_21nov2026.png](file:///home/nomena/projects/mikrotik-smk/denah_topologi_pon_smknuda_21nov2026.png)  
**Backup Terakhir RB750Gr3:** [export_21nov2026_sesi1_terakhir.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_sesi1_terakhir.rsc)

---

## 1. Batasan Keselamatan Mutlak (Anti-Lockout Remote)

**Jalur Nyawa Remote Tailscale (HARAM DISENTUH/DIMATIKAN SAAT REMOTE):**
```text
RB750Gr3 (ether2-PPPOE 10.10.10.1/23, proxy-arp, DHCP dhcp_LAN-Server)
  └─► CRS309 (sfp-sfpplus1 ↔ sfp-sfpplus3, bridge_pppoe, HW-Offload)
        └─► TP-Link TL-SG3210 (Gi1/0/1 ↔ Gi1/0/6)
              └─► R_Swicth_1 (RB941 hAP lite, 100M)
                    └─► smknuda2 (10.10.11.74 — Tailscale Subnet Router)
```
* **Jangan pernah:** *factory/blank reset*, mengubah/mematikan `ether1-WAN` / default route `192.168.1.1`, mengubah IP `10.10.10.1/23` atau `proxy-arp` pada `ether2-PPPOE`, mematikan `dhcp_LAN-Server`, mengubah static lease `smknuda2` (`10.10.11.74`) & `siakanuda2` (`10.10.11.59`), menghapus NAT `#0`/`#1`, atau mematikan SSH port 22.

---

## 2. Hasil Audit & Verifikasi Fakta Lapangan

### A. Jalur WAN / ISP (`ether1-WAN`)
* **ISP:** `AS142370 PT Master Star Network` (IP Publik: `103.227.187.242` — Sumbersewu, Banyuwangi).
* **Paket:** Broadband *up to* 100 Mbps (Rp500.000/bulan). Patokan kecepatan stabil jam sibuk: **~100 Mbps**.
* **Link Fisik:** `1 Gbps Full Duplex` ke Modem ZTE F670L (`192.168.1.1`).
* **Latensi Idle (dari `siakanuda2` 1 Gbps):**
  * RB750Gr3 (`10.10.10.1`): **0,44 ms** | Modem ISP (`192.168.1.1`): **0,84 ms**
  * Cloudflare (`1.1.1.1`): **20,53 ms** | Google (`8.8.8.8`): **33,97 ms**
* **Hasil Speed Test Multi-Stream (Cloudflare, 21 Nov malam):**
  * Download: rata-rata **271,44 Mbps** (puncak WAN **307,6 Mbps**) → CPU RB750Gr3 naik ke **71%** + **13,3% packet loss** *(karena FastTrack mati)*.
  * Upload: puncak burst **287,0 Mbps**, sustained 12 dtk **136,65 Mbps** (0% loss, tanpa bufferbloat).

### B. Topologi L2 Aktual (Terverifikasi via Tabel MAC Hardware)
* **RB750Gr3 `ether2-PPPOE`:** L3 mandiri (bukan bridge), `1 Gbps`, terhubung ke **`CRS309 sfp-sfpplus1`**.
* **CRS309 (`10.10.10.2`, ROS 7.18.2):** `sfp-sfpplus1` & `sfp-sfpplus3` (modul S-RJ01 `1 Gbps`, **HW-Offload `H` aktif**). Port `ether1` kosong (`no-link`). `sfp-sfpplus3` masuk ke **`TP-Link Gi1/0/1`**.
* **TP-Link TL-SG3210 (`10.10.10.3`):**
  * `Gi1/0/1` (`1000M`): Uplink dari CRS309 (`sfp-sfpplus3`)
  * `Gi1/0/2` (`1000M`): **Uplink OLT HIOSO / PON utama** *(catatan: belum punya `storm-control` / `RSTP`!)*
  * `Gi1/0/3` (`1000M`): `LinkUp`, idle
  * `Gi1/0/4` (`1000M`): Router Ruang Server (`ujian4` / `siakanuda@net`, via kabel LAN)
  * `Gi1/0/5` (`1000M`): Server **`siakanuda2`** (`10.10.11.59`, `1 Gbps`) *(saat ini malah terpasang `storm-control`)*
  * `Gi1/0/6` (`100M`): Sub-switch **`R_Swicth_1`** (RB941) → **`smknuda2`** (`10.10.11.74`) & **`CPE220`** (`10.10.10.5`)
  * `Gi1/0/7`, `Gi1/0/9–10` (SFP): `LinkDown`
  * `Gi1/0/8` (`10M Full`): Anomali kecepatan 10 Mbps (perlu cek fisik saat onsite)
* **OLT HIOSO HA7302CST (`10.10.10.4`):** CPU `0%`, RAM `50%`, 21 ONU terdaftar (8 online di PON 2, redaman **`-15,62` s/d `-23,19 dBm`** sangat sehat, latensi lokal **`1,0–1,5 ms`**).
* **Catatan Optik Denah (`ODP 2`):** `ODC (1:8)` → `ODP 1 (1:8)` → `ODP 2 (1:8)` sudah 3 tingkat splitter dari SFP `+9 dBm`. Saat ini masih sehat (`-22` s/d `-23 dBm`), **jangan dicabang splitter lagi di bawah `ODP 2`**.

### C. Hasil Analisis Hardware Endpoint (`GGC-Link G680L-XPON`)
* **Akses Web Admin:** User `superadmin`, Password `ggclinkisthebest` (Port `:8080` di 5 unit, `:80` di unit Ruang Server). Telnet/SSH mati bawaan pabrik.
* **Kelebihan:** Dual-Core ZTE + Hardware NAT, RAM 128–256 MB, port 1 Gbps → sangat cocok & stabil dalam **mode `PPPoE Router`** (tidak perlu diubah ke Bridge/Hotspot).
* **Batas Keras Firmware:**
  * `MaxUserNum`: batas keras **`1 ~ 32` per band** (`32` di 2.4G + `32` di 5G = maksimal **64 HP** per unit jika 2.4G & 5G sama-sama nyala).
  * **Tidak ada *Band Steering* / *Fast Roaming* (`802.11k/v/r`):** Menyamakan nama SSID 2.4G & 5G memicu HP *memantul* (*ping-pong*) dan menolak *connect* saat 2.4G mentok 32 HP. **Wajib pisah nama SSID 2.4G vs 5G** (misal akhiran `-5G`) + turunkan **DHCP Lease Time ke `3600s` (1 jam)** + seragamkan **DNS `10.10.10.1` & `1.1.1.1`**.

---

## 3. Perubahan yang SUDAH DIEKSEKUSI & TERVERIFIKASI (Sesi 1)

### A. MikroTik RB750Gr3 (`10.10.10.1`, ROS v7.25)
1. **Pembersihan Firewall & DNS Lama:**
   * Dihapus: 10 rule Filter (5 sampah CBT `10.10.10.10` & bug `Block SYN Flood TCP 53` yang memblokir 3.017 paket DNS TCP klien + 5 rule isolasi ujian lama), Address-List `Bypass_Status_HP`, NAT zombi `10.10.10.10`, dan DNS Static `smknuda.net`.
   * Sisa bersih: **4 Filter** (`PASSTHROUGH`, `DNS UDP`, `DNS TCP`, `FASTTRACK` masih `disabled`) + **2 NAT asli** (`AKSES REMOTE ONT` & `IZIN INTERNET`).
2. **Optimasi & Penyeragaman DNS:**
   * Upstream DNS MikroTik diubah ke **`1.1.1.1, 8.8.8.8`** (Cloudflare 20 ms sebagai utama, Google 38 ms cadangan) + cache di-flush (cache respon lokal **`1,8 ms`**).
   * DHCP LAN & PPPoE (`profile_UMUM`, `profile_VIP`) → **`10.10.10.1, 1.1.1.1`**
   * DHCP Pondok (`192.168.2.0/24`) → **`192.168.2.1, 1.1.1.1`**
   * DHCP Lab (`192.168.50.0/24`) → **`192.168.50.1, 1.1.1.1`**
3. **Matikan `detect-internet`:** `detect-interface-list=none` → 18 socket UDP `detnet` hilang (`0`).
4. **Queue Type Anti-Lag Baru:**
   * `fq-codel-pppoe`: `kind=fq-codel`, `fq-codel-limit=1024`, `fq-codel-memlimit=4MiB`, `fq-codel-ecn=yes`.
5. **4 Profil PPPoE Baru (Simetris Up=Down + Burst + `change-tcp-mss=yes` + `fq-codel-pppoe` + DNS `10.10.10.1, 1.1.1.1`):**
   * **`SMK_100`**: `100M/100M 150M/150M 80M/80M 20/20 5`
   * **`SMK_50`**: `50M/50M 75M/75M 40M/40M 20/20 6`
   * **`SMK_25`**: `25M/25M 40M/40M 20M/20M 20/20 7`
   * **`SMK_15`**: `15M/15M 25M/25M 12M/12M 20/20 8`
   * *(Profil lama `profile_UMUM` & `profile_VIP` tetap utuh tidak disentuh.)*
6. **Secret Baru (Sementara — Password semua `smknuda`):**
   * `GGC-01` s/d `GGC-06` (`10.10.10.101`–`.106`) dan `HUAWEI-01` s/d `HUAWEI-03` (`10.10.10.201`–`.203`).
   * *Catatan:* Penomoran `GGC-01` s/d `GGC-12` akan disinkronkan ulang agar 100% klop dengan denah terbaru pada sesi berikutnya.

### B. Pilot Router #1 — **SUKSES 100%**
* **`ujian1` (`10.10.10.41:8080`, Ruang ABM 1)** berhasil dimigrasi penuh menjadi **`GGC-02`**:
  * IP Baru & Remote Web: **`http://10.10.10.102:8080`** (`HTTP 200 OK`, 0% loss)
  * Profil Aktif: **`SMK_50`** + dynamic queue **`fq-codel-pppoe`** (`50M/50M`, burst `75M/75M`) aktif otomatis
  * DNS LAN: **`10.10.10.1` & `1.1.1.1`** | Lease Time: **`3600s` (1 jam)**
  * Wi-Fi 2.4G: **`ABM-1`** (Ch 1, 20MHz) | Wi-Fi 5G: **`ABM-1-5G`** (Ch 36, 40MHz)

---

## 4. Peta 7 Router Aktif Saat Ini (Data Live + Pencocokan MAC OLT ↔ MikroTik)

| Status Migrasi | Akun Aktif Sekarang | IP & Port Web | SSID Saat Ini | Lease & DNS Saat Ini | Wi-Fi 2.4G / 5G | Nama OLT Lama (Port) | MAC WAN / PON |
|---|---|---|---|---|---|---|---|
| ✅ **SUDAH PILOT** | **`GGC-02`** *(ex `ujian1`)* | `10.10.10.102:8080` | `ABM-1` / `ABM-1-5G` | `1 jam` / `10.10.10.1, 1.1.1.1` ✅ | ON Ch 1 / ON Ch 36 ✅ | `NA` (`0/1/2:3`) | `..C7:A2` / `..C7:AA` |
| ⏳ Belum | `smknudanet1` *(Kantor)* | `10.10.10.31:8080` | `Kantor-SMK` | `1 jam` / `8.8.8.8, 1.1.1.1` ⚠️ | ON Ch 11 / ON Ch 153 | `NA` (`0/1/2:7`) | `..A9:50` / `..A9:57` |
| ⏳ Belum | `ujian2` *(ABM 2)* | `10.10.10.42:8080` | `ABM-2` | `24 jam` ⚠️ / `10.10.10.1, 8.8.8.8` | ON Ch 6 / **5G MATI** 🔴 | `smknudanet4` (`0/1/2:2`) | `..DF:2F` / `..DF:36` |
| ⏳ Belum | `ujian3` *(ABM 3)* | `10.10.10.43:8080` | `ABM-3` | `24 jam` ⚠️ / `10.10.10.1, 8.8.8.8` | ON Ch 11 / ON Ch 44 | `smknudanet1` (`0/1/2:5`) | `..C4:B5` / `..C4:BC` |
| ⏳ Belum | `ujian4` *(Server)* | `10.10.10.44:80` | `siakanuda@net` *(OPEN)* | `24 jam` 🔴 / `8.8.8.8, 8.8.4.4` ⚠️ | ON Ch 6 / ON Ch 149 (80MHz) | LAN `TP-Link P4` | `..BB:B9` / `..BB:C0` |
| ⏳ Belum | `ujian5` *(Kelas)* | `10.10.10.45:8080` | `smknuda@net-5` *(OPEN)* | `24 jam` 🔴 / `10.10.10.1, 8.8.8.8` | ON Ch 6 / ON Ch 149 (40MHz) | `smknudanet3` (`0/1/2:1`) | `..D0:37` / `..D0:3E` |
| ⏭️ Skip dulu | `smknudanet7` *(Kepsek)* | `10.10.10.39` *(tertutup)* | Huawei Kepsek | — | — | `NA` (`0/1/2:9`) | `..70:40` / `..70:3F` |

---

## 5. Rencana Peta Channel 2.4 GHz (Berdasarkan Denah Gedung — 0% Tabrakan Tembok)

* **Blok Kiri Atas (`ODP 3`):** Ruang 1 (`GGC-01`) **Ch 1** | Ruang 2 (`GGC-02`) **Ch 6** | Kantor SMK (`GGC-03`) **Ch 11** | Lab Komputer (`GGC-04`) **Ch 1**
* **Blok Bawah (`ODP 1`):** Server **Ch 6** | Ruang 3 (`GGC-05`) **Ch 1** | Ruang 4 (`GGC-06`) **Ch 6** | Ruang 5 (`GGC-07`) **Ch 11**
* **Lantai 2 (`ODP 1`):** Ruang 8 **Ch 11** | Ruang 9 **Ch 6**
* **Blok Kanan (`ODP 2`):** Ruang 6 (`GGC-08`) **Ch 1** | Ruang 7 (`GGC-09`) **Ch 6** | Bengkel Otomotif (`GGC-11/12`) **Ch 11**
* **Lebar pita:** `2.4 GHz` wajib **`20 MHz`**; `5 GHz` cukup **`40 MHz`** (channel dipisah: `36, 44, 149, 157`).

---

## 6. Checklist Lanjutan Sesi Berikutnya (Siap Eksekusi Bertahap)

1. **Sinkronkan Nomor Secret `GGC-01` s/d `GGC-12` (+ Ruang Server) sesuai Denah:**
   * Putuskan perbaikan nomor dobel `GGC-09` di denah (Ruang 7 & Ruang 8) + kode router Ruang Server (`GGC-00` / `.100` atau lainnya).
   * Cocokkan posisi fisik 6 unit aktif (`Kantor-SMK`, `ABM-1/2/3`, `siakanuda@net`, `smknuda@net-5`) ke nomor `GGC-xx` final.
2. **Migrasi Sisa 5 Router `G680L-XPON` Aktif (1 per 1):**
   * Terapkan DNS `10.10.10.1 / 1.1.1.1`, Lease Time `3600s` (1 jam), nyalakan 5G di `ujian2`, pisah SSID `-5G`, atur channel anti-tabrakan, dan pindahkan login PPPoE ke `GGC-xx` baru.
3. **Rapikan Penamaan ONU di OLT HIOSO (`10.10.10.4`):**
   * Samakan nama ONU di OLT dengan kode `GGC-xx` & `HUAWEI-01` berdasarkan MAC PON agar sinkron 100% dengan MikroTik.
4. **Pensiunkan Secret & Profil Lama:**
   * Setelah seluruh unit aktif pindah mulus ke `GGC-xx` + `SMK_xx`, baru *disable* secret lama (`ujian1–5`, `smknudanet1`) agar Winbox bersih.
5. **Tahap Optimasi Lanjutan (Saat Jam Kerja / Onsite):**
   * Aktifkan **Selective FastTrack** (khusus trafik non-queue, wajib *Safe Mode*) + uji ulang CPU RB750Gr3.
   * Evaluasi mengaktifkan lagi limit **`queue1` Pondok (`ether3-PONDOK`)** yang saat ini masih `disabled`.
   * Saat onsite di ruang server: pindahkan `storm-control` & `RSTP` TP-Link ke port OLT (`Gi1/0/2`, `Gi1/0/4`) dan cek fisik kabel `Gi1/0/8` (`10M Full`).

---

## 7. Arsip Backup Sesi 1 (`/home/nomena/projects/mikrotik-smk/`)
1. [export_21nov2026_pre_reset.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_pre_reset.rsc) — Kondisi awal sebelum sesi optimasi.
2. [export_21nov2026_step1_firewall_clean.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_step1_firewall_clean.rsc) — Setelah pembersihan Firewall & DNS static lama.
3. [export_21nov2026_step2_dns_detnet.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_step2_dns_detnet.rsc) — Setelah penyeragaman DNS & matikan `detect-internet`.
4. [export_21nov2026_step3_smk_profiles.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_step3_smk_profiles.rsc) — Setelah penambahan `fq-codel-pppoe` & 4 profil `SMK_100/50/25/15`.
5. [export_21nov2026_step4_ggc_secrets.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_step4_ggc_secrets.rsc) — Setelah penambahan secret `GGC-01..06` & `HUAWEI-01..03`.
6. [export_21nov2026_sesi1_terakhir.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_sesi1_terakhir.rsc) — Snapshot terakhir akhir sesi 1.
7. [denah_topologi_pon_smknuda_21nov2026.png](file:///home/nomena/projects/mikrotik-smk/denah_topologi_pon_smknuda_21nov2026.png) — Arsip gambar denah topologi PON SMK NU Darussalam.
