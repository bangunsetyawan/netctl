# Dokumentasi Lengkap Infrastruktur & Audit Jaringan SMK NU DARUSSALAM

Dokumen ini merangkum seluruh hasil audit perangkat keras, telemetri jaringan, analisis konfigurasi backup, serta rekomendasi topologi untuk jaringan **SMK NU DARUSSALAM**.

---

## 1. Peta Topologi & Skema Alur Jaringan

Berdasarkan audit langsung dari perangkat dan file konfigurasi ([conf23-10-26.rsc](file:///C:/Users/NOMENA/Documents/antigravity/cool-mendel/conf23-10-26.rsc) & [sysConfigBackup.cfg](file:///C:/Users/NOMENA/Downloads/sysConfigBackup.cfg)):

```
                       ┌────────────────────────────┐
                       │    SUMBER INTERNET ISP     │
                       │   (Paket 100+ Mbps FO)     │
                       └──────────────┬─────────────┘
                                      │ (Kabel LAN RJ45)
                                      ▼
                       ┌────────────────────────────┐
                       │  MikroTik hEX (RB750Gr3)   │
                       │     IP: 10.10.10.1/23      │
                       │    (Server Utama PPPoE)    │
                       └──────────────┬─────────────┘
                                      │ ether2-PPPOE (Gigabit 1 Gbps)
                                      ▼
                       ┌────────────────────────────┐
                       │  TP-Link JetStream SG3210  │
                       │      IP: 10.10.10.3/23     │
                       │   (L2 Managed Switch Core) │
                       └──────────────┬─────────────┘
                                      │ SFP / GE Uplink (1 Gbps)
                                      ▼
                       ┌────────────────────────────┐
                       │    OLT HIOSO HA7302CST     │
                       │      IP: 10.10.10.4        │
                       │   (2-Port EPON OLT 1.25G)  │
                       └──────┬──────────────┬──────┘
                              │ PON 1        │ PON 2 (Kabel Fiber Optik)
                              │              ▼
                              │     ┌────────────────────────────────┐
                              │     │  Router Klien: GGC LINK G680L  │
                              │     │    User: pppoe-smknudanet2     │
                              │     │   MAC PON: f8:6c:e1:82:bb:c0   │
                              │     │   (Wi-Fi 5 Dual-Band AC1200)   │
                              │     └────────────────────────────────┘
                              ▼
                     ┌──────────────────┐
                     │  ONU Klien Lain  │ (smknudanet, smknudanet1, 3, 4, 5, dll.)
                     └──────────────────┘
```

---

## 2. Inventaris & Spesifikasi Lengkap Perangkat

### A. Router Utama: MikroTik RB750Gr3 (hEX)
* **Identity:** `750Gr3-Server`
* **Versi RouterOS:** `v7.18.2` (Modern, stabil)
* **IP Gateway Utama:** `10.10.10.1/23`
* **Arsitektur CPU:** MediaTek MT7621A Dual-Core 880 MHz (4 Threads) + RAM 256 MB.
* **Alokasi Port Fisik:**
  * **ether1-WAN:** Sumber Internet ISP (`192.168.1.2/24`, Gateway: `192.168.1.1`).
  * **ether2-PPPOE:** Jalur Distribusi Utama (`10.10.10.1/23`) dengan `proxy-arp`, terhubung ke Switch/OLT.
  * **ether3-PONDOK:** Jalur Terpisah Pondok (`192.168.2.1/24`, Limit Queue 30M).
  * **Ether4-CADANGAN:** Jalur Terpisah LAB Komputer (`192.168.50.1/24`, Limit Queue 30M).
  * **ether5-CADANGAN:** Port cadangan kosong.
* **Layanan Utama:**
  * **PPPoE Server:** `service_pppoesmknuda` (Pool IP: `10.10.10.11` s/d `10.10.10.254`).
  * **DHCP Server:** `dhcp_LAN-Server` (Pool: `10.10.11.1` s/d `10.10.11.254`).
  * **Profil Bandwidth:** `profile_UMUM` (Limit 50M/50M) & `profile_VIP` (Limit 120M/120M).

---

### B. Switch Distribusi: TP-Link JetStream TL-SG3210
* **Tipe:** 8-Port Gigabit L2 Managed Switch + 2 SFP Slot
* **IP Management:** `10.10.10.3/23` (IP Sekunder: `192.168.0.1/24`)
* **Default Gateway:** `10.10.10.1` (Mikrotik)
* **Fitur & Proteksi Jaringan:**
  * **Anti-Looping:** Rapid Spanning Tree (`spanning-tree mode rstp`) aktif.
  * **Storm-Control:** Port 5, 6, 7 dibatasi broadcast/multicast maksimal 10 Mbps (`storm-control broadcast 10240`) untuk mencegah banjir paket akibat looping di Access Point/ruang kelas.
  * **Port SFP (Port 9 & 10):** Jalur transmisi optik gigabit (1000Base-X) untuk uplink ke OLT atau switch core.

---

### C. OLT Fiber Optik: HIOSO HA7302CST
* **Tipe:** 2-Port EPON OLT (Kecepatan per PON: 1.25 Gbps simetris)
* **IP Management:** `10.10.10.4`
* **Firmware:** `v7.85 Release20250711`
* **Status Uplink GE:** Port GE Uplink 1 & 2 aktif pada **1000 Mbps Full Duplex**.
* **Karakteristik Protokol:** Menggunakan standar **OAM (IEEE 802.3ah)** non-OMCI, registrasi berbasis MAC Address/LLID.
* **Statistik Klien Terdaftar:**
  * Total ONU: **20 unit** (9 Online, 11 Offline).
  * Klien Aktif Rata-rata memiliki redaman optik sangat baik: `-15.80 dBm` s/d `-23.28 dBm`.

---

### D. Router Klien / Access Point: GGC LINK (G680L-XPON)
* **Tipe Perangkat:** XPON Dual-band ONT Gateway (Basis ZTE Corp Platform).
* **Hardware / Firmware:** HW `V1.1.01`, SW `V1.1.2`, Bootloader `07e3P1T400db`.
* **Identitas Hardware:**
  * MAC Base (LAN): `F8:6C:E1:82:BB:B8`
  * MAC Interface PON (WAN): `f8:6c:e1:82:bb:c0`
  * LOID: `GGCL2982BBB8`
* **Status di OLT HIOSO:** **SUDAH TERDAFTAR RESMI** dengan nama **`pppoe-smknudanet2`** pada port PON 1 (`0/1/1:1`) dan PON 2 (`0/1/2:4`).
* **Kelebihan Utama:**
  * **Port Full Gigabit (1000 Mbps):** Bebas dari masalah bottleneck 100 Mbps.
  * **Dual Uplink (XPON+):** Bisa menerima internet via kabel Fiber Optik SC/UPC maupun via kabel LAN RJ45.
  * **Wi-Fi 5 AC1200:** 2.4 GHz (300 Mbps) + 5 GHz (867 Mbps).
  * **RAM 128–256 MB:** Sanggup menampung 25–40+ gadget secara bersamaan.

---

### E. Router Pembanding: Tenda AC6 (V5.0)
* **Hardware:** Realtek RTL8197FH 1.0 GHz, RAM 64 MB, Flash 8 MB.
* **Firmware:** `V02.03.01.110_multi`
* **Analisis:** Memiliki antena sinyal yang sangat bagus (PA/LNA tebal), namun **memiliki bottleneck fatal pada port fisiknya yang hanya 100 Mbps (Fast Ethernet)**. Internet >100 Mbps akan terpangkas menjadi ~95 Mbps.
* **Rekomendasi:** Sangat ideal digunakan sebagai **Access Point tambahan / Wi-Fi Extender** di area yang banyak sekat dinding, tetapi tidak disarankan sebagai router gateway utama.

---

## 3. Komparasi Head-to-Head: Tenda AC6 vs GGC LINK G680L

| Parameter | Tenda AC6 (V5.0) | GGC LINK G680L-XPON | Hasil Evaluasi |
|---|---|---|---|
| **Port Fisik LAN/WAN** | **10/100 Mbps (Fast Ethernet)** | **10/100/1000 Mbps (Full Gigabit)** | 🏆 **GGC LINK (10x lebih cepat)** |
| **Batas Internet Maksimal** | **Mentok ~94–95 Mbps** | **Tembus hingga 1000 Mbps (1 Gbps)** | **GGC LINK bebas bottleneck** |
| **Port Fiber Optik (PON)** | Tidak Ada | **Ada (SC/UPC Port Biru)** | **GGC LINK cocok langsung ke OLT** |
| **Kapasitas RAM** | 64 MB DDR2 | 128 MB – 256 MB DDR3 | GGC LINK lebih tahan beban banyak user |
| **Kapasitas User Simultan** | 12 – 18 perangkat | 25 – 40+ perangkat | GGC LINK cocok untuk kelas/lab |
| **Penetrasi Sinyal Dinding** | Sangat Kuat (PA/LNA tebal) | Kuat (4 Antena 5 dBi) | Tenda AC6 sedikit unggul tipis |

---

## 4. Evaluasi Paket Internet 100 Mbps via Jalur PON

**Pertanyaan:** *Apakah internet 100 Mbps bisa lancar jaya via jalur PON dengan Mikrotik RB750Gr3?*

**Hasil Audit: SANGAT BISA & SANGAT LANCAR (100% LAYAK).**

Faktor pendukung:
1. **Jalur Pipa EPON OLT (1250 Mbps):** Hanya dibebani 8–10 ONU aktif, sehingga sisa kapasitas bandwidth fiber masih di atas 90%.
2. **Kapasitas RB750Gr3:** Throughput routing mikrotik ini sanggup mencapai 800+ Mbps. Menangani 100 Mbps hanya menggunakan sekitar 15–25% beban CPU.
3. **Akun PPPoE di Mikrotik:**
   * Akun `smknudanet2` saat ini masuk ke `profile_UMUM` dengan limit `50M/50M`.
   * **Tips:** Untuk membuka kecepatan 100 Mbps penuh, ganti profil `smknudanet2` di menu `/ppp secret` menjadi `profile_VIP` (120M) atau buat profil baru `100M/100M`.

---

## 5. Rekomendasi Optimasi Teknis untuk Teknisi SMK NU

1. **Aktifkan Fasttrack di MikroTik RB750Gr3:**
   * Di file konfigurasi baris 93, aturan fasttrack saat ini mati (`disabled=yes`).
   * Aktifkan dengan perintah:
     ```routeros
     /ip firewall filter enable [find comment="FASTTRACK AKSELERASI"]
     ```
   * *Manfaat:* Mengurangi beban CPU Mikrotik hingga 50% saat trafik sekolah sedang ramai streaming atau ujian CBT.
2. **Koneksi GGCLink ke OLT:**
   * Karena MAC PON GGCLink (`f8:6c:e1:82:bb:c0`) sudah terdaftar di OLT sebagai **`pppoe-smknudanet2`**, Anda cukup menancapkan kabel patchcord fiber optik. Statusnya di OLT akan langsung berubah otomatis menjadi **`Up`**.
   * Di web admin GGCLink (`192.168.1.1`), buat koneksi WAN bertipe **PPPoE** dengan username `smknudanet2`.
3. **Pemanfaatan Tenda AC6:**
   * Jadikan Tenda AC6 sebagai Access Point tambahan via kabel LAN dari salah satu port LAN GGCLink untuk memperluas jangkauan Wi-Fi ke ruang guru atau kelas samping.
