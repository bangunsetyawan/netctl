# Dokumentasi & Laporan Teknis Infrastruktur Jaringan
**SMK NU Darussalam, Srono, Banyuwangi**
*Pembaruan Terakhir: 22 November 2026 | Status: Produksi Aktif & Siap Ujian*

---

## 1. Perangkat Inti (Core & Distribusi)

| Perangkat | IP Manajemen | Firmware / OS | Peran Utama | Status |
|---|---|---|---|---|
| **Modem ZTE ISP** | `192.168.1.1` | ISP Default | Gateway Internet (~271 Mbps DL / ~136 Mbps UL, Wi-Fi OFF) | Normal |
| **MikroTik RB750Gr3 (`750Gr3-Server`)** | `10.10.10.1` | RouterOS `v7.25` | Core Router, PPPoE Server, DHCP, DNS Cache, QoS `fq-codel` | Normal |
| **MikroTik CRS309-1G-8S+ (`CRS309-Bridge`)** | `10.10.10.2` | RouterOS `v7.18.2` | Core Switch Fiber/SFP+ (`bridge_pppoe`, HW-Offload `H` aktif) | Normal (CPU 0%) |
| **TP-Link JetStream TL-SG3210** | `10.10.10.3` | FW `v3.0.4` | Switch Distribusi Rak Server & Uplink OLT | Normal (`0` error) |
| **OLT HIOSO HA7302CST** | `10.10.10.4` | FW `v7.85` | OLT EPON (`PON 0/1/2` Produksi, `PON 0/1/1` Praktik TKJ) | Normal (CPU 4%) |
| **Server `siakanuda2`** | `10.10.11.59` | Debian 13 Native | Server Produksi Utama SIAKANUDA (Static Lease) | Normal |
| **Server `smknuda2`** | `10.10.11.74` | Debian 13 Docker | Gitea, Lab/Backup, Tailscale Subnet Router (Static Lease) | Normal |

### Pembagian 5 Port MikroTik RB750Gr3 (`10.10.10.1`)
| Port | Nama Interface | Subnet / Fungsi | Keterangan |
|---|---|---|---|
| `ether1` | `ether1-WAN` | `192.168.1.2/24` → Gateway `192.168.1.1` | Sumber Internet ISP (`1G`) |
| `ether2` | `ether2-PPPOE` | `10.10.10.1/23` (`proxy-arp`) | Uplink `CRS309` → `TP-Link` → Server & OLT (`1G`) |
| `ether3` | `ether3-PONDOK` | `192.168.2.1/24` | Jalur HTB Pondok (`100M Full`, broadcast terisolasi fisik) |
| `ether4` | `Ether4` | `192.168.50.1/24` | Jalur Lab Komputer 20 PC + Wi-Fi Lab |
| `ether5` | `ether5-CADANGAN` | *(Kosong)* | Port cadangan / colok laptop WinBox teknisi darurat |

---

## 2. Manajemen IP Pool, DHCP Server & Alokasi Alamat

### A. Daftar IP Pool & DHCP Server (`/ip pool` & `/ip dhcp-server`)
| Nama Pool | Range Dinamis | DHCP Server | Interface | Lease Time | DNS Server | Alokasi Blok Statis (Reserved) |
|---|---|---|---|---|---|---|
| **`pool_PPPOE`** | `10.10.10.11 – 10.10.10.254` | *(PPPoE Server)* | `ether2-PPPOE` | — | `10.10.10.1, 1.1.1.1` | `.1–.10` Core/Mgmt; `.101–.110` & `.201` Secret Statis |
| **`pool_DHCP`** | `10.10.11.100 – 10.10.11.254` | `dhcp_LAN-Server` | `ether2-PPPOE` | **`12h`** | `10.10.10.1, 1.1.1.1` | `.1–.99` Khusus Server (`siakanuda2` `.59`, `smknuda2` `.74`) & Printer |
| **`pool_PONDOK`** | `192.168.2.10 – 192.168.2.254` | `dhcp-pondok` | `ether3-PONDOK` | **`2h`** | `192.168.2.1, 1.1.1.1` | `.2–.9` Khusus IP Manajemen AP Pondok (`.2`, `.3`, dll.) |
| **`pool_LAB`** | `192.168.50.10 – 192.168.50.254` | `LAB` | `Ether4` | **`2h`** | `192.168.50.1, 1.1.1.1` | `.2–.9` Khusus IP Manajemen AP/Printer Lab |

### B. Daftar Static Lease Server Utama (`dhcp_LAN-Server`)
| IP Address | MAC Address | Hostname | Keterangan |
|---|---|---|---|
| `10.10.11.59` | `30:65:EC:C8:7E:00` | `siakanuda2` | Server Produksi SIAKANUDA |
| `10.10.11.74` | `14:DA:E9:5C:F4:1A` | `smknuda2` | Server Lab/Backup & Tailscale Gateway |

---

## 3. Manajemen Bandwidth (Simple Queue Hierarkis & `fq-codel`)

Semua antrian utama menggunakan queue type **`fq-codel-pppoe`** (`kind=fq-codel`, `limit=1024`, `memlimit=4MiB`, `ecn=yes`) untuk mencegah *bufferbloat* dan paket drop saat padat.

| Urutan | Nama Queue | Target | Parent | Prio | Limit-At (UL/DL) | Max-Limit (UL/DL) | Fungsi |
|---|---|---|---|---|---|---|---|
| `#0` | **`0_BYPASS_LOKAL`** | Semua LAN/Pondok/Lab → `dst=10.10.10.0/23` | `none` | `8` | `0/0` | `0/0` (Unlimited) | Bypass akses lokal ke SIAKANUDA, server & manajemen |
| `#3` | **`TOTAL_TRAFIC`** | `10.10.10.0/23, 192.168.2.0/24, 192.168.50.0/24` | `none` | `8` | `0/0` | **`130M / 200M`** | Induk Global Internet Sekolah + Pondok |
| ↳ | **`1_SERVER_LAN`** | `10.10.11.0/24` | `TOTAL_TRAFIC` | **`1`** | `20M / 20M` | `100M / 150M` | Server `siakanuda2`, `smknuda2`, PC BDCOM |
| ↳ | **`2_SMK_PPPOE`** | `10.10.10.0/24` | `TOTAL_TRAFIC` | **`3`** | `60M / 100M` | `120M / 180M` | Induk semua router PPPoE SMK (`SMK_100/50/25/15`) |
| ↳ | **`3_LAB_KOMPUTER`** | `192.168.50.0/24` | `TOTAL_TRAFIC` | **`4`** | `20M / 30M` | `60M / 80M` | Lab Komputer 20 PC + Wi-Fi Lab |
| ↳ | **`4_PONDOK`** | `192.168.2.0/24` | `TOTAL_TRAFIC` | **`6`** | `30M / 50M` | `90M / 95M` | Jalur HTB Pondok (mengalah otomatis saat SMK padat) |

### Profil PPPoE Standar SMK (Otomatis Masuk di Bawah `2_SMK_PPPOE`)
| Profil | Rate Limit (UL/DL) | Burst (UL/DL) | Prioritas | Peruntukan |
|---|---|---|---|---|
| **`SMK_100`** | `100M / 100M` | `150M / 150M` (20s) | `5` | Kantor SMK, Ruang Kepsek, Ruang Server |
| **`SMK_50`** | `50M / 50M` | `75M / 75M` (20s) | `6` | Seluruh Ruang Kelas / Ruang Ujian (`GGC-01` s.d. `GGC-09`) |
| **`SMK_25`** | `25M / 25M` | `40M / 40M` (20s) | `7` | Ruang pendukung / AP tambahan |
| **`SMK_15`** | `15M / 15M` | `25M / 25M` (20s) | `8` | Endpoint ringan (`TL-WR840N` / sudut gedung) |

> **Verifikasi Uji Beban Live (22 Nov 2026):** Seluruh antrian `fq-codel` (`TOTAL_TRAFIC` 21,1 juta paket, `GGC-xx`, `3_LAB_KOMPUTER`, `4_PONDOK`) mencatat **0 paket drop (`0,00%`)**, dibanding profil lama `default-small` (`ujian4`) yang mengalami **4,52% paket drop**.

---

## 4. Peta Sinkron 1-ke-1 Router Ujian (`GGC-01` s.d. `GGC-09`) & OLT PON `0/1/2`

Standar penomoran: nomor **`GGC-XX` = Nomor Ruang (`RUANG_X`) = Oktet akhir IP (`10.10.10.1XX`) = Nama ONU di OLT**.
Acuan setelan radio & DHCP router kelas: [MASTER_KONFIG_GGC_LINK_SMKNUDA.md](file:///home/nomena/projects/mikrotik-smk/MASTER_KONFIG_GGC_LINK_SMKNUDA.md).

### A. 9 Ruang Ujian / Kelas (`SMK_50`, Password PPPoE: `smknuda`)
| Kode Secret & OLT | IP PPPoE | SSID 2.4G / 5G | Ch 2.4G / 5G | MAC WAN (MikroTik) | MAC PON (OLT) | Port OLT & Status (22 Nov) |
|---|---|---|---|---|---|---|
| **`GGC-01`** | `10.10.10.101` | `RUANG_1` / `RUANG_1_5G` | `6` / `149` | *(siap besok: eks Kantor)* | *(siap besok)* | Secret siap pakai |
| **`GGC-02`** | `10.10.10.102` | `RUANG_2` / `RUANG_2_5G` | `1` / `36` | `F8:6C:E1:70:C7:A2` | `f8:6c:e1:70:c7:aa` | `0/1/2:3` (Master, fisik Down 09:56) |
| **`GGC-03`** | `10.10.10.103` | `RUANG_3` / `RUANG_3_5G` | `1` / `44` | `F8:6C:E1:7B:DF:2F` | `f8:6c:e1:7b:df:36` | `0/1/2:2` (**Up** `-23.19 dBm`, Master) |
| **`GGC-04`** | `10.10.10.104` | `RUANG_4` / `RUANG_4_5G` | `6` / `149` | `F8:6C:E1:6B:C4:B5` | `f8:6c:e1:6b:c4:bc` | `0/1/2:5` (**Up** `-15.62 dBm`, Master) |
| **`GGC-05`** | `10.10.10.105` | `RUANG_5` / `RUANG_5_5G` | `11` / `36` | *(siap besok)* | *(siap besok)* | Secret siap pakai |
| **`GGC-06`** | `10.10.10.106` | `RUANG_6` / `RUANG_6_5G` | `11` / `157` | `F8:6C:E1:70:D0:37` | `f8:6c:e1:70:d0:3e` | `0/1/2:1` (**Up** `-17.93 dBm`, Master) |
| **`GGC-07`** | `10.10.10.107` | `RUANG_7` / `RUANG_7_5G` | `1` / `44` | *(siap besok)* | *(siap besok)* | Secret siap pakai |
| **`GGC-08`** | `10.10.10.108` | `RUANG_8` / `RUANG_8_5G` | `6` / `157` | *(siap besok)* | *(siap besok)* | Secret siap pakai |
| **`GGC-09`** | `10.10.10.109` | `RUANG_9` / `RUANG_9_5G` | `11` / `36` | *(siap besok)* | *(siap besok)* | Secret siap pakai |

### B. Perangkat Non-Kelas di OLT PON `0/1/2`
| Nama OLT | Secret Target | IP Target | MAC WAN | MAC PON (OLT) | Port OLT & Keterangan |
|---|---|---|---|---|---|
| **`KANTOR-SMK`** | `KANTOR-SMK` (`SMK_100`) | `.110` *(skrg `smknudanet1` `.31`)* | `F8:6C:E1:80:A9:50` | `f8:6c:e1:80:a9:57` | `0/1/2:7` (`-20.76 dBm`), besok pindah Ruang 1 |
| **`HUAWEI-01`** | `HUAWEI-01` (`SMK_100`) | `.201` *(skrg `smknudanet7` `.39`)* | `E4:2D:7B:4C:70:40` | `e4:2d:7b:4c:70:3f` | `0/1/2:9` (`-22.22 dBm`), cek adaptor 12V |
| **`BDCOM-01`** | *(Pure Bridge)* | — | — | `84:79:73:19:5f:c9` | `0/1/2:10` (`-22.22 dBm`) |
| **`BDCOM-02`** | *(Pure Bridge)* | — | `90:9A:4A:6F:8A:C9` | `84:79:73:19:61:53` | `0/1/2:11` (`-18.93 dBm`, balik: `TL-WR840N`) |

---

## 5. Pengamanan Firewall & Layer 2 (Versi Ringkas 7 Baris — Baseline Siap Uji Lapangan)

> **Catatan Kondisional:** Aturan firewall ini disusun seringkas mungkin (**hanya 7 baris**) sebagai fondasi awal agar mudah dibaca di WinBox dan fleksibel menyesuaikan perubahan topologi besok. Jika saat pengujian/troubleshoot di lapangan perlu membuka akses sementara, cukup *disable* 3 rule `drop` (nomor **#2, #5, #6**).

### A. Kunci Layer 2 & Service MikroTik
- **Layer 2 (`ADMIN_IF` = hanya `ether2-PPPOE` & `ether5-CADANGAN`):** `Neighbor Discovery`, `MAC-Telnet`, dan `MAC-WinBox` dibatasi ke `ADMIN_IF` → RB750Gr3 tidak muncul di tab *Neighbors* WinBox dari arah Pondok, Lab, maupun WAN.
- **IP Services:** `ftp (21)`, `telnet (23)`, `api (8728)`, `api-ssl (8729)` dinonaktifkan; hanya `ssh (22)`, `winbox (8291)`, dan `www (80)` yang aktif.

### B. 3 Kelompok Address-List
- **`ADMIN_TRUSTED`** *(Bebas Akses Penuh)*: `10.10.11.74` (`smknuda2` / **Tailscale Admin Beng** dari Wi-Fi mana saja atau seluler), `10.10.11.59` (`siakanuda2`), `10.10.11.1–10.10.11.20` (blok IP statis laptop teknisi di rak server), `10.10.10.44` (Wi-Fi Ruang Server `ujian4`).
- **`CORE_INFRA`** *(Dikunci dari Non-Admin)*: `192.168.1.0/24` (**Modem ZTE ISP `192.168.1.1`**), `10.10.10.1–10.10.10.10` (**RB750Gr3, CRS309, TP-Link, OLT HIOSO, AP Core**).
- **`PRIVATE_SMK_PROTECTED`** *(Dikunci dari Pondok)*: `10.10.10.0/23`, `192.168.1.0/24`, `192.168.50.0/24`.

### C. Daftar Lengkap 7 Baris Firewall Filter (`/ip firewall filter`)
| # | Chain | Aksi | Target / Kondisi | Fungsi |
|---|---|---|---|---|
| **0** | `input` | `accept` | `established,related` | `1. [INPUT]` Koneksi aktif tetap lancar (anti putus) |
| **1** | `input` | `accept` | `src-address-list=ADMIN_TRUSTED` | `2. [INPUT]` Admin (Tailscale & Server) bebas akses MikroTik |
| **2** | `input` | **`drop`** | `tcp dst-port=21,22,23,80,443,8291,8728,8729` | `3. [INPUT]` Selain Admin DILARANG buka WinBox/WebFig/SSH MikroTik *(DNS, DHCP, Ping tetap otomatis jalan)* |
| **3** | `forward` | `accept` | `established,related` | `4. [FORWARD]` Trafik balasan tetap lancar (termasuk admin ke Pondok) |
| **4** | `forward` | `accept` | `src-address-list=ADMIN_TRUSTED` | `5. [FORWARD]` Admin bebas akses Modem ZTE, Core, OLT & Router |
| **5** | `forward` | **`drop`** | `dst-address-list=CORE_INFRA` | `6. [FORWARD]` Selain Admin DILARANG buka Modem ZTE (`192.168.1.1`) & Core (`.1–.10`) |
| **6** | `forward` | **`drop`** | `in-interface=ether3-PONDOK`, `dst-address-list=PRIVATE_SMK_PROTECTED` | `7. [FORWARD]` Pondok DILARANG masuk ke jaringan SMK & Lab (hanya Internet) |

> **Akses Mobile Admin di Lapangan:** Konek Wi-Fi mana saja (Pondok/Kelas/Lab/4G) → aktifkan **Tailscale** → otomatis masuk lewat `10.10.11.74` (`ADMIN_TRUSTED`) dan bebas cek semua perangkat. Akses web `:8080` ke router kelas tidak diblokir di firewall agar pengecekan di lapangan tetap praktis.

---

## 6. Daftar Backup & Tool Otomasi Lokal (`/home/nomena/projects/mikrotik-smk/`)
- **Backup MikroTik RB750Gr3 Terbaru:** [export_22nov2026_step12_firewall_7rules_rapi.rsc](file:///home/nomena/projects/mikrotik-smk/export_22nov2026_step12_firewall_7rules_rapi.rsc)
- **Backup MikroTik CRS309:** [export_crs309_21nov2026.rsc](file:///home/nomena/projects/mikrotik-smk/export_crs309_21nov2026.rsc)
- **Backup Switch TP-Link TL-SG3210:** [tplink_running_config_21nov2026.cfg](file:///home/nomena/projects/mikrotik-smk/tplink_running_config_21nov2026.cfg)
- **Backup Flash OLT HIOSO:** [olt_hioso_backup_22nov2026.cfg](file:///home/nomena/projects/mikrotik-smk/olt_hioso_backup_22nov2026.cfg)
- **Script Otomasi Router Kelas:** [ggc_tool.py](file:///home/nomena/projects/mikrotik-smk/ggc_tool.py)
- **Script Telemetri OLT:** [olt_telemetry.py](file:///home/nomena/projects/mikrotik-smk/olt_telemetry.py)
- **Script CLI Switch TP-Link:** [tplink_cli.py](file:///home/nomena/projects/mikrotik-smk/tplink_cli.py)
- **Checklist Onsite Besok:** [PLAN_ONSITE_BESOK_SMKNUDA.md](file:///home/nomena/projects/mikrotik-smk/PLAN_ONSITE_BESOK_SMKNUDA.md)
