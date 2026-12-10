# Spesifikasi Detail Internal & Hardware: Tenda AC6 (AC1200 Smart Dual-Band)

Dokumen ini memuat data teknis lengkap hasil pembacaan telemetri langsung dari perangkat Tenda AC6 yang terhubung ke PC, dipadukan dengan analisis internal hardware (*teardown*), arsitektur chipset, dan skema PCB berdasarkan sertifikasi FCC (FCC ID: `V7TAC6`).

---

## 1. Data Telemetri Langsung (Live Telemetry dari Perangkat Anda)

Berdasarkan pembacaan jaringan dan tangkapan layar antarmuka admin web (`http://192.168.0.1/index.html`):

| Parameter | Nilai Hasil Pemeriksaan | Keterangan |
|---|---|---|
| **Versi Firmware** | **`V02.03.01.110_multi`** | **Identifikasi pasti: Tenda AC6 Hardware V5.0** |
| **Alamat IP Router (Gateway)** | `192.168.0.1` | Default gateway Tenda |
| **Subnet Mask** | `255.255.255.0` (/24) | Rentang subnet lokal |
| **Alamat MAC Perangkat** | `58:D9:D5:50:92:E0` | Terdaftar atas Shenzhen Tenda Technology Co., Ltd. |
| **Status Konfigurasi** | Selesai Setup Awal | Waktu tersinkronisasi (`2026-10-23 09:25`) |
| **Fitur Pemeliharaan Otomatis** | Aktif (*Enabled*) | Reboot otomatis jam 02:00–05:30 jika trafik < 3 KB/s |
| **DHCP Server** | Aktif | Pool: `192.168.0.100` – `192.168.0.200` |
| **SSID Bawaan (2.4 GHz)** | `Tenda_5092E0` | Mengambil 6 digit terakhir MAC Address |
| **SSID Bawaan (5 GHz)** | `Tenda_5092E5_5G` | Mengambil variasi MAC Address 5 GHz |
| **Port Link Speed Fisik** | 100 Mbps (Fast Ethernet) | Kecepatan fisik interface Ethernet 5 |

---

## 2. Arsitektur Komponen Internal Pasti: Tenda AC6 V5.0 (Realtek)

Dengan versi firmware **`V02.03.01.xx`**, perangkat Anda dipastikan merupakan revisi **Tenda AC6 V5.0**. Berbeda dengan V1/V2 lawas yang menggunakan Broadcom, V5.0 menggunakan platform silikon dari **Realtek**:

* **Processor (SoC):** **Realtek RTL8197FH / RTL8197FN**
  * **Clock Speed:** **1.0 GHz (1000 MHz)** MIPS 24KEc
  * **Fabrikasi:** 28 nm High Performance Compact (HPC) – lebih hemat daya dan lebih dingin dibanding versi Broadcom lama.
* **RAM (System Memory):** **64 MB DDR2** (terintegrasi langsung dalam kemasan SoC RTL8197F).
* **Storage (ROM/Flash):** **8 MB SPI NOR Flash** (misalnya GigaDevice / Winbond SPI Flash).
* **Radio 2.4 GHz:** Terintegrasi di dalam SoC RTL8197F (2T2R 802.11b/g/n, hingga 300 Mbps).
* **Radio 5 GHz:** **Realtek RTL8812BR / RTL8812FR** (802.11ac Wave 2 2T2R, hingga 867 Mbps, mendukung MU-MIMO & Beamforming+).
* **Ethernet Switch:** Integrated Fast Ethernet Switch (1x WAN 10/100 + 3x LAN 10/100).

---

## 3. Komponen Fisik & Layout PCB

1. **Antena:**
   * 4 unit antena eksternal berkekuatan **5 dBi** (atau 6 dBi pada batch produksi baru).
   * Tipe antena: *Dual-band PCB Dipole Omni-directional*.
   * Pemasangan: Kabel koaksial mikro disolder permanen langsung ke jalur RF PCB (bukan soket U.FL).
2. **Pendinginan (Thermal):**
   * *Fanless passive cooling*.
   * Menggunakan heatsink plat aluminium di atas chip utama dengan pelat perisai logam (*RF EMI Shielding Cans*) untuk meminimalisasi interferensi frekuensi tinggi.
3. **Port & Antarmuka Jaringan:**
   * **1x WAN RJ45:** 10/100 Mbps (Fast Ethernet) dengan isolasi magnetik transformer.
   * **3x LAN RJ45:** 10/100 Mbps (Fast Ethernet).
   * *Catatan:* Seluruh port berbasis Fast Ethernet (maksimal riil ~94–95 Mbps throughput TCP).
4. **Header Debug / Serial (UART Console):**
   * Pada permukaan PCB terdapat 4 titik *solder pads* UART berurutan: **3.3V (VCC) - RX - TX - GND**.
   * Baudrate standar: `115200 8N1` (berguna untuk unbricking atau melihat bootloader CFE/U-Boot).
5. **Power Management Onboard:**
   * **Input Adaptor:** 9V DC / 0.85A atau 12V DC / 1.0A (tergantung paket penjualan).
   * **Regulator Daya Internal:** Sirkuit step-down converter (buck regulator seperti Monolithic Power MP1470 / Richtek) untuk menurunkan tegangan ke 3.3V, 1.5V (DDR), dan 1.1V (Core VDD).

---

## 4. Karakteristik RF (Radio Frequency) & Nirkabel

* **Standar Wi-Fi:** IEEE 802.11ac/a/n 5 GHz & IEEE 802.11b/g/n 2.4 GHz.
* **MIMO Configuration:** 2x2:2 (2 Transmit, 2 Receive, 2 Spatial Streams) pada masing-masing pita frekuensi.
* **Beamforming+:** Mendukung transmisi terarah (*explicit beamforming*) ke perangkat klien yang kompatibel pada band 5 GHz.
* **Fitur Band:** Mendukung *Smart Dynamic Band Steering* (dapat menggabungkan nama SSID 2.4 GHz & 5 GHz menjadi satu, saat ini statusnya nonaktif/terpisah).
* **Sensitivitas Penerimaan (Typical):**
  * 802.11b (11 Mbps): -91 dBm
  * 802.11g (54 Mbps): -74 dBm
  * 802.11n (HT20/MCS7): -70 dBm
  * 802.11ac (VHT80/MCS9): -60 dBm

---

## 5. Analisis Kekuatan Sinyal, Kapasitas User, & Batasan Bandwidth (Bottleneck)

### A. Kekuatan Hardware & Penetrasi Sinyal (RF Coverage)
* **Konfigurasi Antena:** 4 buah antena eksternal 5 dBi / 6 dBi *Omni-directional high-gain* (2 antena dedikasi untuk 2.4 GHz, 2 antena untuk 5 GHz).
* **Penguat Sinyal (PA & LNA / FEM):** Dilengkapi chip penguat sinyal independen (*Power Amplifier* untuk memperkuat daya pancar dan *Low Noise Amplifier* untuk menangkap sinyal balik dari gadget).
* **Beamforming+:** Pada pita 5 GHz, memfokuskan transmisi langsung ke arah posisi perangkat klien aktif, bukan hanya menyebar melingkar.
* **Jangkauan Riil Lapangan:**
  * **Pita 2.4 GHz:** Mampu menembus **2 lapis dinding bata biasa** dengan radius jangkauan efektif **15–20 meter** (area rumah ~70–90 m²).
  * **Pita 5 GHz:** Efektif untuk **1 sekat dinding ringan** atau area los terbuka dengan radius **7–10 meter**.

### B. Kemampuan User (Kapasitas Perangkat Terhubung)
Dibatasi oleh kapasitas memori **RAM 64 MB DDR2** dan ukuran tabel koneksi (*NAT Conntrack Table*):

| Kategori Beban | Jumlah Perangkat Maksimal | Keterangan & Karakteristik |
|---|---|---|
| **Klaim Brosur Pabrik** | Hingga 20–30 perangkat | Hanya teori (perangkat idle/standby tanpa beban trafik) |
| **Beban Normal (Campuran)** | **12 – 18 perangkat** | Browsing, media sosial, chat, smart TV, dan IoT ringan |
| **Beban Berat (Heavy Load)** | **8 – 12 perangkat** | Gaming online bersamaan, streaming 4K, download/torrent intensif |

*Catatan:* Jika user melebihi 20 perangkat aktif sekaligus, router akan mulai mengalami lonjakan *latency* (ping bengkak), paket *drop*, hingga panas atau reboot otomatis.

### C. Batasan Bandwidth & Analisis Bottleneck Fisik
Tenda AC6 memiliki fenomena *bottleneck* arsitektur yang cukup mencolok:

| Skenario Jalur Data | Throughput Maksimal Riil | Faktor Pembatas (*Bottleneck*) |
|---|---|---|
| **Internet WAN (Kabel dari ISP)** | **~94 – 95 Mbps** | **Port fisik 100 Mbps (Fast Ethernet)** |
| **Wi-Fi 2.4 GHz (Akses Internet)** | **~50 – 75 Mbps** | Kepadatan kanal 2.4 GHz & batasan port WAN |
| **Wi-Fi 5 GHz (Akses Internet)** | **~94 – 95 Mbps** | **Mentok di limit port WAN 100 Mbps** |
| **Lokal Wi-Fi 5 GHz ke Wi-Fi 5 GHz** | **~250 – 400 Mbps** | Throughput nirkabel lokal tanpa melalui port kabel switch |

> **Kesimpulan Bottleneck:** Meskipun Wi-Fi 5 secara teoritis mendukung 867 Mbps, Anda **tidak akan pernah bisa mendapatkan kecepatan internet di atas 100 Mbps** di HP/laptop karena seluruh port fisik (WAN & LAN) hanya berkecepatan 100 Mbps. Paket internet langganan di atas 100 Mbps (misalnya 150–200 Mbps) akan terpangkas menjadi ~95 Mbps.

---

## 6. Analisis Firmware & Kompatibilitas OpenWrt

* **Firmware Asli (Stock):**
  * Berbasis embedded Linux OS (Kernel 2.6.x untuk Broadcom / 3.x untuk Realtek) dengan struktur rootfs SquashFS terkompresi LZMA.
  * Web management engine: GoAhead WebServer modifikasi Tenda (*Reasy UI framework*).
* **Status OpenWrt / Custom Firmware:**
  * **Tidak Direkomendasikan / Tidak Didukung Penuh.**
  * *Penyebab:* SoC Broadcom (BCM53573) dan Realtek (RTL8197F/RTL8812BR) menggunakan driver radio nirkabel *proprietary* (tertutup). Jika dipaksakan boot OpenWrt, modul Wi-Fi biasanya mati total atau tidak stabil karena ketiadaan driver sumber terbuka (*mac80211/ath9k/mt76 standard*).
  * Kapasitas Flash 8 MB dan RAM 64 MB juga berada di batas minimum untuk standar OpenWrt modern.

---

## 7. Ringkasan Kesimpulan & Rekomendasi Penggunaan

Router Tenda AC6 V5.0 yang terhubung ini adalah router **AC1200 kelas budget berarsitektur SoC Realtek RTL8197F (1.0 GHz) dengan RAM 64 MB dan Flash 8 MB**. 

* **Kelebihan Utama:** Amplifikasi sinyal nirkabel sangat baik di kelas harganya (4 antena + PA/LNA + Beamforming+) dan kestabilan frekuensi 5 GHz bebas interferensi.
* **Keterbatasan Utama:** Seluruh port fisik masih Fast Ethernet (10/100 Mbps) sehingga menjadi *bottleneck* mutlak untuk paket internet di atas 100 Mbps, serta RAM 64 MB membatasi jumlah user simultan (maksimal ideal 12–18 perangkat).
* **Rekomendasi:** Sangat ideal untuk rumah tinggal, kontrakan, atau kos dengan paket internet 20 s/d 100 Mbps. Kurang cocok untuk paket internet >100 Mbps atau lingkungan publik/kantor dengan 20+ user aktif.
