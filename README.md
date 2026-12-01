# MIKROTIK-SMK — Pusat Operasi & Otomasi Jaringan SMK NU Darussalam

**Penanggung Jawab:** Bangun Setyawan (**Beng**)  
**Pembaruan Terakhir:** 30 November 2026  
**Lokasi Kerja:**
- PC Utama (`nomena`): `/home/nomena/projects/mikrotik-smk/`
- Server Lokal Sekolah (`smknuda2` — `10.10.11.74` / Tailscale `100.98.131.115`): `/home/smknuda2/mikrotik-smk/`

Seluruh perkakas Python di repositori ini dibangun dengan **Python Standard Library murni (`0` dependency eksternal)** sehingga dapat langsung dijalankan di server atau PC Linux mana pun tanpa instalasi paket tambahan.

---

## Struktur Direktori Utama

- **`inventory/devices.json`** — *Single Source of Truth* daftar seluruh perangkat inti, server, OLT port, MAC WAN/PON, dan 11 endpoint router ruangan (`GGC-01` s/d `GGC-09`, `KANTOR-SMK`, `LAB-KOMPUTER`, `HUAWEI-01`).
- **`tools/`** — Modul CLI & otomasi jaringan:
  - `netctl.py` — Orkestrator utama (`drift`, `sync`, `mode`, `ssid`, `pondok`, `telemetry`).
  - `olt_telemetry.py` — Pembaca status & redaman Rx dBm ONU dari OLT HIOSO (`10.10.10.4`).
  - `tplink_cli.py` — Eksekutor CLI Telnet otomatis Switch TP-Link `TL-SG3210` (`10.10.10.3`).
  - `ggc_tool.py` & `ggc_vlan20_helper.py` — Driver ZTE OEM (GGC-Link G680L) untuk radio Wi-Fi, DHCP, dan Bridge `VLAN 20`.
  - `fleet_audit.py` — Audit read-only serentak OLT + GGC-Link.
  - `telemetry_db.py` — Blackbox SQLite recorder & UDP Syslog receiver (`:5140`).
- **`web/`** — Aplikasi Web Panel PWA (`app.py` + `static/index.html`) yang berjalan di `smknuda2:8088` via systemd `netctl-web.service`.
- **`hotspot-smknuda/`** — Template Captive Portal HTML ringan (`flash/hotspot-smknuda` di `RB750Gr3`).
- **`backups/`** — Arsip ekspor `.rsc` MikroTik (`RB750Gr3` & `CRS309`) dan `.cfg` Switch/OLT.
- **`docs/`** — Dokumentasi arsitektur, topologi, laporan operasi VLAN 20, dan `BRIEF_MUS_JARINGAN_SMKNUDA.md`.

---

## Ringkasan Perangkat Inti & Alamat Akses

| Perangkat | IP Manajemen | Fungsi Utama | Metode Kendali |
|---|---|---|---|
| **Modem ZTE ISP** | `192.168.1.1` | Sumber Internet (~270M DL / ~135M UL) | Web Port 80 |
| **MikroTik RB750Gr3 (`750Gr3-Server`)** | `10.10.10.1` | Core Router, PPPoE, DHCP, DNS, Hotspot VLAN 20 (`172.16.20.1/22`), QoS `fq-codel` | SSH (`22`), WinBox (`8291`) |
| **MikroTik CRS309 (`CRS309-Bridge`)** | `10.10.10.2` | Core Switch Fiber SFP+ L2 HW-Offload | SSH (`22`), WinBox (`8291`) |
| **TP-Link TL-SG3210** | `10.10.10.3` | Managed Switch Distribusi (`VLAN 1` + `VLAN 20 Tagged`) | `./tools/tplink_cli.py` (`23`) |
| **OLT HIOSO HA7302CST** | `10.10.10.4` | OLT EPON (`PON 0/1/2` Produksi) | `./tools/olt_telemetry.py` (`80`) |
| **Port Darurat Admin (`ether5-CADANGAN`)** | `10.10.99.1/24` | Akses Darurat Rak Server (Statik `.2–.9` / Pool `.10–.50`) | WinBox / SSH / MAC-WinBox |
| **Web Panel NetCtl (`smknuda2`)** | `10.10.11.74:8088` | PWA Kontrol Ruangan + Poller + Syslog `:5140` | Browser via Tailscale (`100.98.131.115:8088`) |

---

## Perintah Cepat Harian (`netctl.py`)

```bash
# 1. Cek kondisi live & selisih konfigurasi seluruh router + OLT (Read-Only)
python3 tools/netctl.py drift

# 2. Saklar Mode Ruangan: 'harian' (Hotspot smknuda@net ON) atau 'ujian' (RUANG_X ON, Hotspot OFF)
python3 tools/netctl.py mode harian all          # Dry-run (cek rencana dulu)
python3 tools/netctl.py mode harian all --apply  # Eksekusi nyata

# 3. Ubah nama SSID / ON-OFF / Password pada ruangan tertentu
python3 tools/netctl.py ssid --slot 1 --name24 "UJIAN_1" --name5 "UJIAN_1_5G" --enable on GGC-03 --apply

# 4. Cek redaman optik ONU di OLT HIOSO
python3 tools/olt_telemetry.py

# 5. Kontrol atau cek bandwidth Pondok (4_PONDOK)
python3 tools/netctl.py pondok status
python3 tools/netctl.py pondok kbm --apply
python3 tools/netctl.py pondok normal --apply

# 6. Lihat laporan Blackbox Telemetri & Syslog 24 jam terakhir
python3 tools/netctl.py telemetry report --hours 24
```

Panduan operasional lengkap untuk asisten AI (Mus / `agy` / agen lain) tersedia di [`BRIEF_MUS_JARINGAN_SMKNUDA.md`](docs/BRIEF_MUS_JARINGAN_SMKNUDA.md).
