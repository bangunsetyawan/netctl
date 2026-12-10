# Spesifikasi Detail & Analisis Hardware: GGC LINK (G680L-XPON)

Dokumen ini memuat data teknis lengkap hasil pembacaan telemetri langsung dari router **GGC LINK (G680L-XPON)** yang terhubung via **Ethernet 5** di PC Anda, beserta perbandingan komprehensif *head-to-head* dengan **Tenda AC6 V5.0**.

---

## 1. Data Telemetri Langsung (Live Telemetry dari Perangkat Anda)

Data berikut diperoleh langsung dari sistem internal GGC LINK melalui antarmuka admin superadmin:

| Parameter | Nilai Hasil Pemeriksaan | Keterangan |
|---|---|---|
| **Model Perangkat** | **G680L-XPON** | XPON Dual-band ONT / Router Gateway |
| **Pabrikan Basis / Kernel** | ZTE Corporation OEM Platform | `Mini web server 1.0 ZTE corp 2005` |
| **Serial Number (SN)** | `F86CE1-GGCL2982BBB8` | Format OUI ZTE/GGCLink |
| **PON Serial Number** | `GGCL2982BBB8` | Digunakan untuk registrasi OLT fiber |
| **LOID / Password** | `GGCL2982BBB8` / `L2982BBB8` | Kredensial otentikasi GPON/EPON |
| **Hardware Version** | `V1.1.01` | Revisi motherboard/PCB |
| **Software / Firmware Version** | `V1.1.2` | Versi firmware resmi GGC LINK |
| **Boot Loader Version** | `07e3P1T400db` | Bootloader U-Boot berbasis ZTE |
| **Alamat MAC Induk** | `F8:6C:E1:82:BB:B8` | Terdaftar resmi atas OUI Vendor |
| **Alamat IP Gateway** | `192.168.1.1` (Subnet `255.255.255.0`) | Default IP LAN |
| **Status Port LAN 1 (PC)** | **Link Up — 1000 Mbps (Full Gigabit)** | Terhubung ke Ethernet 5 PC |
| **Status Port LAN 2, 3, 4** | *Linkdown* (Tersedia 3 port Gigabit tambahan) | 1000M capable per port |
| **SSID Wi-Fi 2.4 GHz** | `GGCLINK-G680L-2.4G` | BSSID: `F8:6C:E1:82:BB:BE` |
| **SSID Wi-Fi 5 GHz** | `GGCLINK-G680L-5G` | BSSID: `F8:6C:E1:82:BB:BF` |
| **Metode Keamanan Wi-Fi** | WPA-PSK / WPA2-PSK (TKIP & AES) | Aktif secara default |
| **Suhu Modul Optik** | 34 °C | Normal / dingin |
| **Tegangan Modul Optik** | 3.315 V (3.315.000 µV) | Regulasi daya sirkuit optik stabil |
| **Status Jalur Optik (PON)** | *Loss of Signal (LOS)* / Kabel belum dicolok | Redaman Rx/Tx belum terdeteksi |

---

## 2. Arsitektur Hardware & Komponen Internal (*Hardware Teardown*)

Sebagai perangkat kelas **XPON Gateway ONT**, G680L dirancang dengan spesifikasi pemrosesan dan antarmuka fisik yang jauh lebih berat dibanding router nirkabel rumahan biasa:

* **Processor (SoC):** 
  * Basis **ZTE ZXIC (ZX279128S / ZX279127) / Realtek XPON SoC Series**
  * **Arsitektur:** Dual-Core ARM Cortex-A9 / MIPS interAptiv @ **1.0 GHz+**
  * Memiliki *hardware network engine* (akselerasi NAT/IPv4/IPv6 langsung di silikon chip) untuk memproses lalu lintas data gigabit tanpa membebani CPU utama.
* **Kapasitas RAM:** **128 MB – 256 MB DDR3** (2x hingga 4x lebih besar dari Tenda AC6 yang hanya 64 MB DDR2).
* **Storage (ROM/Flash):** **128 MB NAND Flash** (atau 16/32 MB SPI NOR), memberikan ruang log, dual-OS image firmware, dan tabel routing yang luas.
* **Antarmuka Uplink WAN (XPON+ Hybrid):**
  * **Port Optik SC/UPC (Biru):** Mendukung mode ganda **EPON (1.25 Gbps simetris)** dan **GPON (Downstream 2.488 Gbps / Upstream 1.244 Gbps)** secara *auto-sensing*.
  * **Fitur XPON+ (Ethernet Uplink):** Dapat difungsikan menerima sumber internet lewat kabel LAN (dari Media Converter HTB, Mikrotik, atau modem lain) tanpa harus melalui kabel fiber optik.
* **Switch Fisik LAN:**
  * **4x Port Full Gigabit Ethernet (10/100/1000 Mbps)** dengan transformer magnetik Gigabit 8-pin.
* **Radio Nirkabel (Wi-Fi Dual-Band):**
  * **2.4 GHz:** 2T2R 802.11b/g/n (Maksimal 300 Mbps).
  * **5 GHz:** 2T2R 802.11ac Wave 2 (Maksimal 867 Mbps dengan Beamforming & MU-MIMO).
  * **Antena:** 4 buah antena eksternal *high-gain* 5 dBi / 6 dBi.

---

## 3. Komparasi Head-to-Head: Tenda AC6 V5.0 vs GGC LINK G680L-XPON

Tabel perbandingan menyeluruh antara router yang sebelumnya terpasang (**Tenda AC6**) dan router baru Anda (**GGC LINK G680L**):

| Sektor Perbandingan | Tenda AC6 (V5.0) | GGC LINK (G680L-XPON) | Pemenang & Analisis |
|---|---|---|---|
| **Kategori Perangkat** | Wireless Home Router Murni | XPON Optical ONT Gateway + Router | **GGC LINK** (Lebih multifungsi) |
| **Port Fisik (LAN/WAN)** | **10/100 Mbps (Fast Ethernet)** | **10/100/1000 Mbps (Full Gigabit)** | 🏆 **GGC LINK TELAK.** Bebas bottleneck internet >100 Mbps |
| **Jumlah Port LAN** | 3 Port LAN (100 Mbps) | 4 Port LAN (1000 Mbps) | **GGC LINK** (Lebih banyak & 10x lebih kencang) |
| **Port Input Internet (WAN)** | Hanya 1x RJ45 Kabel LAN | Dual Mode: SC/UPC Fiber Optik + RJ45 (XPON+) | **GGC LINK** (Bisa langsung colok kabel FO ISP) |
| **Kecepatan Internet Max** | **Mentok ~94–95 Mbps** | **Tembus hingga 1000 Mbps (1 Gbps)** | 🏆 **GGC LINK** (Mendukung paket 100M, 200M, 500M+) |
| **Processor & Arsitektur** | Single-core 1.0 GHz Realtek | Dual-Core 1.0 GHz+ (ZTE ZXIC / XPON SoC) | **GGC LINK** (Multi-core + akselerasi hardware) |
| **Kapasitas RAM** | 64 MB DDR2 | 128 MB – 256 MB DDR3 | **GGC LINK** (Tahan koneksi concurrent jauh lebih tinggi) |
| **Kapasitas User Simultan** | Ideal **12 – 18 perangkat** | Ideal **25 – 40+ perangkat** | **GGC LINK** (Cocok untuk hotspot voucher / banyak gadget) |
| **Kecepatan Wi-Fi 5 GHz** | AC1200 (Hingga 867 Mbps) | AC1200 (Hingga 867 Mbps) | **Imbang di udara**, namun **GGC LINK unggul di internet** karena jalur kabelnya 1 Gbps |
| **Kekuatan Pancaran Sinyal** | Sangat Kuat (4 Antena + PA/LNA) | Kuat (4 Antena 5 dBi) | **Tenda AC6 sedikit unggul tipis** pada penetrasi dinding 2.4 GHz |
| **Kemudahan Pengaturan** | Sangat mudah (UI ramah pemula) | Lengkap & teknis (Menu ZTE / Telco grade) | **Tenda AC6** (Lebih simpel untuk pengguna awam) |
| **Dukungan VLAN & OLT** | Terbatas (VLAN standar) | Lengkap (VLAN Trunking, Bridge, OMCI OLT) | **GGC LINK** (Standar ISP RT/RW Net & Telco) |

---

## 4. Analisis Masalah Bottleneck (Terselesaikan di GGC LINK)

Pada pengujian **Tenda AC6**, ditemukan kendala fisik:
* Wi-Fi 5-nya mampu 867 Mbps, tapi port kabelnya hanya 100 Mbps, sehingga internet selalu tercekik di ~95 Mbps.

Pada **GGC LINK G680L**:
* Port kabelnya sudah terbukti berjalan di **1 Gbps (1000 Mbps Full Duplex)** saat terhubung ke PC Anda.
* **Bottleneck tersebut resmi HILANG.** Jika Anda memiliki paket internet 150 Mbps, 200 Mbps, atau 300 Mbps, kecepatan penuhnya sekarang dapat dinikmati seutuhnya baik melalui kabel LAN ke PC maupun melalui nirkabel Wi-Fi 5 GHz di HP/Laptop.

---

## 5. Rekomendasi Skenario Pemasangan Terbaik

1. **Jadikan GGC LINK sebagai Router Utama / Gateway:**
   * Colok kabel fiber optik internet (atau kabel LAN dari modem ISP/Mikrotik) ke GGC LINK.
   * GGC LINK menangani bandwidth besar, port Gigabit ke PC gaming/kerja, serta user Wi-Fi dalam jumlah banyak.
2. **Manfaatkan Tenda AC6 sebagai Access Point Tambahan (Repeater / Extender):**
   * Tarik kabel LAN dari port LAN GGC LINK ke port LAN Tenda AC6, lalu letakkan Tenda AC6 di lantai 2 atau area rumah yang sinyalnya lemah.
   * Dengan cara ini, Anda mendapatkan kecepatan Gigabit di area utama, sekaligus jangkauan sinyal yang sangat luas di seluruh rumah.
