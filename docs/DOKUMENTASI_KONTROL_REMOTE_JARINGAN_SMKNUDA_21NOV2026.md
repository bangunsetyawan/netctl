# Dokumentasi Kontrol Remote & Audit Infrastruktur Jaringan SMK NU Darussalam
**Tanggal Audit & Sinkronisasi:** 21 November 2026  
**Operator:** Bangun Setyawan (Beng) via PC Linux `nomena` (Tailscale Remote)

---

## 1. Ringkasan Eksekutif & Status Akses Perangkat

Seluruh perangkat jaringan inti di SMK NU Darussalam telah berhasil dihubungkan, dipasangkan kunci SSH / modul otomasi CLI, diverifikasi konektivitasnya dari rumah via Tailscale (Subnet Router via `smknuda2`), dan seluruh konfigurasinya telah dicadangkan (*backup*) secara lokal di PC `nomena`.

| No | Perangkat | IP Address | Tipe / Model | Metode Remote dari PC `nomena` | Status Autentikasi | File Backup Lokal di PC `nomena` |
|:--:|---|:---:|---|---|:---:|---|
| **1** | **Router Utama** | `10.10.10.1` | MikroTik RB750Gr3 (RouterOS v7.25 mmips) | SSH Port 22 | ✅ Kunci `id_ed25519` (User `admin`) | `backup_21nov2026_pre_reset.backup`<br>`export_21nov2026_pre_reset.rsc` |
| **2** | **Switch Backbone** | `10.10.10.2` | MikroTik CRS309-1G-8S+ (RouterOS v7.18.2 arm) | SSH Port 22 | ✅ Kunci `id_ed25519` (User `admin`) | `backup_crs309_21nov2026.backup`<br>`export_crs309_21nov2026.rsc` |
| **3** | **Switch Distribusi** | `10.10.10.3` | TP-Link JetStream TL-SG3210 (Firmware v3.0.4) | Telnet CLI Port 23 via `tplink_cli.py` | ✅ User `beng` (`beng99123`) & Enable Privilege | `tplink_running_config_21nov2026.cfg` |
| **4** | **OLT Fiber Optik** | `10.10.10.4` | HIOSO HA7302CST (Firmware v7.85 Release20250711) | Web API Port 80 via `olt_telemetry.py` | ✅ HTTP Basic Auth `beng` (`beng99123`) | Telemetri Riil 21 ONU (8 Online) |

---

## 2. Detail Konfigurasi Tiap Perangkat

### A. Router Utama: MikroTik RB750Gr3 (`10.10.10.1`)
* **Identity:** `750Gr3-Server`
* **Arsitektur:** MediaTek MT7621A Dual-Core 880 MHz (4 vCPU), RAM 256 MB.
* **Peran:** Router Gateway ISP, DHCP Server (`dhcp_LAN-Server`), PPPoE Server (`service_pppoesmknuda`), DNS Resolver.
* **Alokasi Port Fisik:**
  * `ether1-WAN`: Sumber Internet ISP (`192.168.1.2/24`, Gateway: `192.168.1.1`).
  * `ether2-PPPOE`: Jalur Distribusi Utama (`10.10.10.1/23`, proxy-arp) ke CRS309, Switch TP-Link, Server Sekolah, dan OLT.
  * `ether3-PONDOK`: Jalur LAN HTB Pondok (`192.168.2.1/24`).
  * `Ether4-CADANGAN`: Jalur Lab Komputer (`192.168.50.1/24`).
  * `ether5-CADANGAN`: Port Kosong.
* **Kunci SSH:**
  * Public key `nomena` (`ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFHzdJd+aeCx3r+4OrNJj/k5v7s7LlbWZPnzlQegYAEw`) aktif pada user `admin`.
  * Cara akses langsung:
    ```bash
    ssh admin@10.10.10.1
    ```

---

### B. Core Switch: MikroTik CRS309-1G-8S+ (`10.10.10.2`)
* **Identity:** `CRS309-Bridge`
* **Arsitektur:** Marvell ARM 800 MHz (2 vCPU), RAM 512 MB.
* **Peran:** Fiber Backbone Distribution Switch / Aggregator Uplink.
* **Interface Aktif:**
  * `bridge_pppoe`: Menggabungkan port `sfp-sfpplus1`, `sfp-sfpplus3`, dan `ether1`.
  * IP Address: `10.10.10.2/23` (Network: `10.10.10.0/23`, Gateway: `10.10.10.1`).
* **Kunci SSH:**
  * Public key `nomena` (`id_ed25519`) telah dimasukkan ke `/user ssh-keys`.
  * Cara akses langsung:
    ```bash
    ssh admin@10.10.10.2
    ```

---

### C. Switch Distribusi: TP-Link JetStream TL-SG3210 (`10.10.10.3`)
* **Hardware / Firmware:** TL-SG3210 v3.0, Firmware `3.0.4 Build 20220624 Rel.60744`.
* **Karakteristik SSH:** Switch ini hanya mendukung host key legacy `ssh-dss` bawaan pabrik yang ditolak oleh OpenSSH modern (v10+).
* **Solusi Otomasi:** Menggunakan driver CLI Telnet otomatis yang telah dibuat:
  * File script: [`/home/nomena/projects/mikrotik-smk/tplink_cli.py`](file:///home/nomena/projects/mikrotik-smk/tplink_cli.py)
  * Kredensial: User `beng`, Password `beng99123`.
  * Cara eksekusi perintah:
    ```bash
    # Cek informasi sistem
    ./tplink_cli.py "show system-info"
    
    # Cek status seluruh port
    ./tplink_cli.py "show interface status"
    
    # Ambil running configuration
    ./tplink_cli.py "show running-config"
    ```
* **Status Fisik Port (Hasil Audit 21 Nov 2026):**
  * `Gi1/0/1` s/d `Gi1/0/5`: LinkUp 1000M Full Duplex.
  * `Gi1/0/6`: LinkUp 100M Full Duplex.
  * `Gi1/0/7`: LinkDown.
  * `Gi1/0/8`: LinkUp 10M Full Duplex.
  * `Gi1/0/9` & `Gi1/0/10` (SFP): LinkDown.

---

### D. OLT Fiber Optik: HIOSO HA7302CST (`10.10.10.4`)
* **Firmware:** `v7.85 Release20250711`.
* **Uptime Sistem:** 3 hari, 3 jam, 10 menit (Beban CPU 2%, RAM 50.17%).
* **Solusi Otomasi:** Script telemetri HTTP otomatis:
  * File script: [`/home/nomena/projects/mikrotik-smk/olt_telemetry.py`](file:///home/nomena/projects/mikrotik-smk/olt_telemetry.py)
  * Kredensial: User `beng`, Password `beng99123`.
  * Cara penggunaan:
    ```bash
    ./olt_telemetry.py
    ```
* **Status Klien PON (Hasil Audit 21 Nov 2026):**
  * Total Terdaftar: **21 ONU** | **Online: 8 unit** (semuanya pada PON 2) | **Offline: 13 unit**.
  * **Kualitas Redaman Sinyal Rx Optik (Sangat Sehat):**
    * `0/1/2:1` (`pppoe-smknudanet3`) : **`-17.93 dBm`** (Sangat Baik)
    * `0/1/2:2` (`pppoe-smknudanet4`) : **`-23.19 dBm`** (Baik)
    * `0/1/2:3` (`NA`) : **`-20.86 dBm`** (Baik)
    * `0/1/2:5` (`pppoe-smknudanet1`) : **`-15.62 dBm`** (Sangat Baik)
    * `0/1/2:7` (`NA`) : **`-20.76 dBm`** (Baik)
    * `0/1/2:9` (`NA`) : **`-22.15 dBm`** (Baik)
    * `0/1/2:10` (`NA`) : **`-22.22 dBm`** (Baik)
    * `0/1/2:11` (`NA`) : **`-18.93 dBm`** (Baik)

---

## 3. Daftar Berkas Baru yang Dihasilkan

Seluruh berkas tersimpan di `/home/nomena/projects/mikrotik-smk/`:

1. [backup_21nov2026_pre_reset.backup](file:///home/nomena/projects/mikrotik-smk/backup_21nov2026_pre_reset.backup) — Backup biner Router MikroTik RB750Gr3.
2. [export_21nov2026_pre_reset.rsc](file:///home/nomena/projects/mikrotik-smk/export_21nov2026_pre_reset.rsc) — Export skrip Router MikroTik RB750Gr3.
3. [backup_crs309_21nov2026.backup](file:///home/nomena/projects/mikrotik-smk/backup_crs309_21nov2026.backup) — Backup biner Switch MikroTik CRS309.
4. [export_crs309_21nov2026.rsc](file:///home/nomena/projects/mikrotik-smk/export_crs309_21nov2026.rsc) — Export skrip Switch MikroTik CRS309.
5. [tplink_running_config_21nov2026.cfg](file:///home/nomena/projects/mikrotik-smk/tplink_running_config_21nov2026.cfg) — Running configuration Switch TP-Link TL-SG3210.
6. [tplink_cli.py](file:///home/nomena/projects/mikrotik-smk/tplink_cli.py) — Alat otomasi CLI untuk switch TP-Link TL-SG3210.
7. [olt_telemetry.py](file:///home/nomena/projects/mikrotik-smk/olt_telemetry.py) — Alat telemetri dan pembaca redaman ONU OLT HIOSO.
8. [nomena.pub](file:///home/nomena/projects/mikrotik-smk/nomena.pub) — Kunci publik Ed25519 PC `nomena`.
9. [tplink_rfc4716.pub](file:///home/nomena/projects/mikrotik-smk/tplink_rfc4716.pub) & [tplink_openssh.pub](file:///home/nomena/projects/mikrotik-smk/tplink_openssh.pub) — Kunci publik RSA 2048-bit khusus TP-Link.
10. [DOKUMENTASI_KONTROL_REMOTE_JARINGAN_SMKNUDA_21NOV2026.md](file:///home/nomena/projects/mikrotik-smk/DOKUMENTASI_KONTROL_REMOTE_JARINGAN_SMKNUDA_21NOV2026.md) — Dokumen ini.

---

## 4. Panduan Eksekusi Tahap Berikutnya (Reset & Optimasi MikroTik)

Sebelum melanjutkan tahap pembersihan data (*reset*) pada sesi berikutnya:
1. **Peringatan Remote:** Jangan lakukan reset konfigurasi total (factory default) tanpa bootstrap script, karena jalur rute Tailscale di-relay oleh server `smknuda2` melalui port LAN MikroTik `10.10.10.1`.
2. **Agenda Pembersihan:**
   * `/ip dns cache flush` (Pembersihan cache DNS).
   * Pembersihan tabel DHCP lease lama yang kadaluarsa.
   * Reset Connection Tracking & Firewall Counters.
   * Hapus rule-rule firewall zombi/bekas CBT lama (`disabled=yes`).
   * Optimasi FastTrack dan Bufferbloat (FQ-CoDel/CAKE pada RouterOS v7).
