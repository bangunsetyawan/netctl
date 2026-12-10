# Blueprint Topologi Jaringan SMK NU DARUSSALAM

**Dokumen Status:** Master Blueprint Hasil Verifikasi Diagram Lapangan  
**Arsip Gambar Skema:** [topologi_real_smknuda.png](file:///F:/MIKROTIK-SMK/topologi_real_smknuda.png)  
**Terakhir Diperbarui:** 23 Oktober 2026

---

## 1. Diagram Alur Jaringan End-to-End

```mermaid
flowchart TD
    ISP["🌐 INTERNET (ISP Lokal / ZTE F670L)"] -->|Kabel LAN Biru| RB750["Router Utama: MikroTik RB750Gr3 (hEX)\nIP: 10.10.10.1/23"]
    
    %% Cabang Pondok
    RB750 -->|Port 3 / ether3-PONDOK| HTB["HTB Converter (LAN to Fiber)"]
    HTB -->|Fiber Optik 1-Core| PONDOK["ONT / Router Asrama Pondok\n(Subnet: 192.168.2.0/24)"]

    %% Cabang Backbone
    RB750 -->|Port 2 / ether2-PPPOE| CRS309["Core Switch: MikroTik CRS309-1G-8S\n(10G SFP+ Aggregator)"]

    %% Cabang Kantor dari CRS309
    CRS309 -->|Kabel Hijau: LAN Jalur Kantor| RB941_KANTOR["Sub-Switch: MikroTik RB941 (hAP lite)\nMode: Switch"]
    RB941_KANTOR --> PC_KANTOR["🖥️ PC KANTOR (Administrasi TU)"]
    RB941_KANTOR --> TENDA["📶 Wi-Fi Kantor: Tenda AC6 V5.0\n(Dual-Band AC1200)"]

    %% Cabang Distribusi Utama dari CRS309
    CRS309 -->|Kabel Merah / Port SFP 10| TPLINK["Switch Distribusi: TP-Link TL-SG3210\n(8-Port Gigabit L2 Managed)"]

    %% Cabang Lab Komputer
    TPLINK -->|Kabel LAN UTP Cat6| LAB["💻 LAB KOMPUTER (20 PC Siswa/CBT)\n(Koneksi Kabel Gigabit Murni)"]

    %% Cabang Access Point Sekolah
    TPLINK -->|Kabel Merah| RB941_AP["Sub-Switch: MikroTik RB941 (hAP lite)\nMode: Switch"]
    RB941_AP --> CPE220["📡 Outdoor AP: TP-Link CPE220\n(Lapangan / Area Terbuka)"]
    RB941_AP --> ARCHER["📶 Indoor AP: TP-Link Archer C54\n(Dual-Band Koridor)"]

    %% Cabang OLT & Fiber PON
    TPLINK -->|Port 5, 6, 7 (Storm-Control)| OLT["OLT HIOSO HA7302CST\n(2-Port EPON 1.25 Gbps)"]

    %% Jalur PON 1
    OLT -->|PON 1: Kabel Kuning| OTB["OTB 24 Core (Optical Termination Box)"]
    OTB --> ODC1["ODC (Optical Distribution Cabinet)"]
    ODC1 --> ODP1["ODP (Splitter 1:8)"]
    ODP1 --> R1["🏠 Router 1 (Ruang 1)"]
    ODP1 --> R2["🏠 Router 2 (Ruang 2)"]

    %% Jalur PON 2
    OLT -->|PON 2: Kabel Kuning Langsung| ODC2["ODC (Optical Distribution Cabinet)"]
    ODC2 --> ODP_A["ODP 1 (Splitter 1:8)"]
    ODC2 --> ODP_B["ODP 2 (Splitter 1:8)"]
    ODC2 --> ODP_C["ODP 3 (Splitter 1:8)"]
    ODP_A --> R3["🏠 Router 3"]
    ODP_A --> R4["🏠 Router 4"]
    ODP_B --> R5["🏠 Router 5"]
    ODP_C --> R6["🏠 Router 6"]
    ODP_C --> R7["🏠 Router 7 / Cadangan"]
```

---

## 2. Analisis Struktur Topologi & Poin Kunci

Berdasarkan dokumen skema kelas TKJ dan diagram teknis aktual:

### 1. Tingkat Inti (*Core Layer*):
* **Modem ISP ZTE F670L** bertindak sebagai *bridging* / sumber internet utama yang masuk ke **MikroTik RB750Gr3 (ether1)**.
* **MikroTik RB750Gr3** memikul beban L3 (Routing, PPPoE Server, DHCP Server, Firewall, dan Queue Limit).
* Pemisahan langsung jalur Pondok di **Port 3 (ether3)** via HTB Media Converter menjamin bahwa trafik asrama santri tidak akan menyedot habis alokasi bandwidth akademik di jam sekolah.

### 2. Tingkat Agregasi (*Aggregation / Distribution Layer*):
* **MikroTik CRS309-1G-8S** bertindak sebagai *fiber core aggregator*.
* Dari CRS309, jalur dipecah menjadi 2:
  1. **Jalur Kantor (Kabel Hijau):** Langsung ke sub-switch **RB941 hAP lite Kantor**, melayani PC Kantor dan Tenda AC6. Jalur ini terlindungi dari gangguan trafik lab siswa.
  2. **Jalur Switch TP-Link TL-SG3210 (Kabel Merah / SFP 10):** Melayani Lab Komputer, AP Sekolah, dan OLT HIOSO.

### 3. Tingkat Akses (*Access Layer*):
* **Lab Komputer (20 PC):** Terhubung via kabel LAN Gigabit langsung ke switch TP-Link tanpa melewati Wi-Fi atau OLT. Ini konfigurasi **terbaik** untuk pelaksanaan Asesmen Nasional (ANBK) atau Ujian Sekolah berbasis CBT.
* **Jaringan Nirkabel Sekolah:**
  * **TP-Link CPE220:** Menjangkau area luar/halaman sekolah dengan daya pancar tinggi.
  * **TP-Link Archer C54:** Menjangkau area lorong/koridor dalam ruangan.
* **Jaringan Fiber Optik (PON):**
  * **PON 1:** Melalui **OTB 24 Core** menuju ODC, lalu ke ODP Splitter 1:8 untuk ruang kelas.
  * **PON 2:** Langsung ke ODC outdoor dan dipecah ke 3 ODP (ODP 1, ODP 2, ODP 3) untuk menjangkau router klien 3 s/d 7+.

---

## 3. Rencana Aksi Tahap Awal untuk Kestabilan Maksimal

1. **Aktivasi Fasttrack di RB750Gr3:**
   * Sangat mendesak agar CPU MikroTik utama tetap dingin saat 20 PC Lab + puluhan HP siswa aktif bersamaan.
2. **Pencegahan DHCP Rogue di Dua Unit RB941:**
   * Pastikan kedua unit RB941 hAP lite benar-benar berada di mode **Pure Switch** (semua port di-bridge, DHCP Server dinonaktifkan total).
3. **Penerapan Tagged VLAN di CRS309 & TP-Link TL-SG3210:**
   * Di tahap rapat berikutnya, kita bisa memetakan VLAN ID:
     * `VLAN 10`: Manajemen Perangkat (`10.10.10.0/24`)
     * `VLAN 20`: Kantor & Tata Usaha (`192.168.20.0/24`)
     * `VLAN 30`: Lab Komputer 20 PC (`192.168.50.0/24`)
     * `VLAN 40`: Wi-Fi Siswa / Hotspot Publik (`192.168.40.0/23`)
     * `VLAN 50`: Jalur PPPoE Klien OLT (`10.10.10.0/23`)
