# MASTER DIREKTORI JARINGAN: SMK NU DARUSSALAM
**Lokasi Penyimpanan:** `F:\MIKROTIK-SMK\`  
**Terakhir Diperbarui:** 23 Oktober 2026

Direktori ini berisi seluruh master blueprint topologi, dokumen per-perangkat (modular), skrip utilitas operasional, telemetri audit perangkat keras, serta file konfigurasi cadangan (*backup*) untuk infrastruktur jaringan di **SMK NU DARUSSALAM**.

---

## 🗺️ Master Blueprint Topologi Jaringan

* **[topologi_jaringan_sekolah_smknuda.md](file:///F:/MIKROTIK-SMK/topologi_jaringan_sekolah_smknuda.md)**  
  *Dokumen master arsitektur end-to-end lengkap, bagan alur Mermaid, analisis jalur Lab 20 PC, Kantor, Pondok, dan OLT.*
* **[topologi_real_smknuda.png](file:///F:/MIKROTIK-SMK/topologi_real_smknuda.png)**  
  *Arsip gambar skema teknis visual perangkat riil di rak server sekolah.*

---

## 📑 Dokumentasi Modular Per-Perangkat (Rapat Perancangan Topologi)

1. **[perangkat_mikrotik_rb750gr3.md](file:///F:/MIKROTIK-SMK/perangkat_mikrotik_rb750gr3.md)**  
   *Router Utama / Gateway Internet / PPPoE Core Server & Bandwidth Manager.*
2. **[perangkat_crs309.md](file:///F:/MIKROTIK-SMK/perangkat_crs309.md)**  
   *MikroTik Cloud Router Switch CRS309-1G-8S+IN (Core Fiber SFP+ Aggregator antargedung).*
3. **[perangkat_switch_tplink_tlsg3210.md](file:///F:/MIKROTIK-SMK/perangkat_switch_tplink_tlsg3210.md)**  
   *Switch Distribusi TP-Link JetStream TL-SG3210 (L2 Managed Switch, RSTP, Storm-Control).*
4. **[perangkat_olt_hioso.md](file:///F:/MIKROTIK-SMK/perangkat_olt_hioso.md)**  
   *OLT Fiber Optik HIOSO HA7302CST & Pasif Optik (OTB 24 Core, ODC, ODP 1-3).*
5. **[perangkat_router_klien_ap.md](file:///F:/MIKROTIK-SMK/perangkat_router_klien_ap.md)**  
   *Sub-Switch RB941 Kantor & AP, Tenda AC6, Archer C54, TP-Link CPE220 Outdoor, dan Router Klien 1-7.*

---

## 📁 Berkas Cadangan Konfigurasi, Skrip & Otomasi

| Nama Berkas | Tipe / Format | Keterangan & Deskripsi |
|---|:---:|---|
| **[id_mikrotik_audit.pub](file:///F:/MIKROTIK-SMK/id_mikrotik_audit.pub)** | SSH Public Key | Kunci publik untuk user read-only `audit-ai` di MikroTik RB750Gr3. |
| **[conf23-10-26.rsc](file:///F:/MIKROTIK-SMK/conf23-10-26.rsc)** | Script RouterOS | File cadangan konfigurasi MikroTik RB750Gr3 (RouterOS v7.18.2). |
| **[sysConfigBackup.cfg](file:///F:/MIKROTIK-SMK/sysConfigBackup.cfg)** | Konfigurasi Switch | File cadangan konfigurasi Switch TP-Link TL-SG3210. |
| **[mikrotik_ssh.ps1](file:///F:/MIKROTIK-SMK/mikrotik_ssh.ps1)** | Skrip PowerShell | Alat bantu login SSH ke MikroTik (`10.10.10.1`) dengan sistem password masked aman. |
| **[Buka_Mikrotik_SSH.bat](file:///F:/MIKROTIK-SMK/Buka_Mikrotik_SSH.bat)** | Launcher Batch | Shortcut klik 2x untuk membuka sesi terminal SSH ke MikroTik. |
| **[ggclink_g680l_spesifikasi_detail.md](file:///F:/MIKROTIK-SMK/ggclink_g680l_spesifikasi_detail.md)** | Dokumen Teknis | Audit teknis hardware & telemetri GGC LINK G680L-XPON. |
| **[tenda_ac6_spesifikasi_detail.md](file:///F:/MIKROTIK-SMK/tenda_ac6_spesifikasi_detail.md)** | Dokumen Teknis | Audit teknis hardware & analisis port Fast Ethernet Tenda AC6 V5.0. |

---

## 🌐 Rangkuman Alamat IP & Akses Perangkat Jaringan

| Perangkat | Peran / Posisi | Alamat IP Akses | Port Aktif | Kredensial / Catatan |
|---|---|---|---|---|
| **MikroTik RB750Gr3** | Router Gateway & PPPoE Core | `10.10.10.1` | 22 (SSH), 8291 (Winbox), 80 | Lihat `.env` |
| **TP-Link TL-SG3210** | L2 Managed Distribution Switch | `10.10.10.3` | 80 (Web), 23 (Telnet), 22 | Lihat `.env` |
| **HIOSO HA7302CST** | 2-Port EPON OLT (Fiber Optik) | `10.10.10.4` | 80 (Web Management) | Lihat `.env` |
| **GGC LINK G680L** | Client ONT / Access Point Dual-Band | `10.10.10.101-109` | 8080 / 80 (Web ZTE Platform) | Lihat `.env` |
