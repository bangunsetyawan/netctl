# Spesifikasi Detail & Kapasitas Maksimal: TP-Link Pharos CPE220 v2.0

Dokumen ini memuat spesifikasi teknis lengkap, batas kemampuan maksimal hardware, dan analisis kapasitas riil dari unit **TP-Link CPE220 Hardware v2.0 (`10.10.10.5`)** di Ruang Server SMK NU Darussalam. Seluruh data inti diverifikasi langsung dari pembacaan kernel/root shell (`BusyBox ash`) pada tanggal **2 Desember 2026**.

---

## 1. Identitas & Telemetri Live Unit (`10.10.10.5`)

| Parameter | Nilai Hasil Pembacaan Live | Keterangan |
|---|---|---|
| **Model & Revisi Hardware** | **`CPE220 v2.0`** (`/tmp/device-info` = `CPE220:2.0`) | Versi 2.0 (masih memiliki 2 port LAN & CPU MIPS 74Kc) |
| **Versi Firmware** | `Pharos OS 2.1.0 Build 20170609 Rel. 57434` | Kernel `Linux 2.6.31 PREEMPT` |
| **MAC Address (`br0`/`eth0`/`ath0`)** | `50:C7:BF:65:7A:1E` | Terhubung ke `TL-SG3210` port `Gi1/0/6` (`100M Full`) |
| **IP & Subnet Manajemen** | `10.10.10.5/23` (`255.255.254.0`) | Gateway `10.10.10.1`, Mode **Access Point Bridge (`br0`)** |
| **Kode Regulasi Radio** | `CountryID: 360` (**Indonesia**) | Membatasi EIRP sesuai regulasi frekuensi lokal |
| **Mode Radio Aktif (`ath0`)** | `11NGHT20` (`802.11b/g/n`, `20 MHz`, Short GI `ON`) | PHY Rate `144.4 Mbps`, MIMO `2x2` (`chainmask 3/3`) |
| **Pemakaian RAM Saat Idle** | `~22 MB` terpakai dari `64 MB` (`~40 MB` efektif lega) | Beban CPU sangat ringan (`load average: 0.02`) |

---

## 2. Spesifikasi Maksimal Hardware (Level Board & Chipset)

Revisi **CPE220 v2.0** secara hardware justru lebih unggul di sisi arsitektur CPU dan jumlah port dibanding generasi lebih baru (v3.0 yang dipangkas menjadi 1 port LAN dan CPU MIPS 24Kc):

### A. SoC, Memori, & Penyimpanan
* **Processor (SoC):** **Qualcomm Atheros `AR9344` (`AR934x`)**
  * **Arsitektur Core:** **MIPS 74Kc V4.12** (*superscalar out-of-order pipeline* dengan ekstensi `mips16` & `dsp`).
  * **Clock Speed:** **`560 MHz`** (`279.55 BogoMIPS`).
* **RAM:** **`64 MB` DDR2 SDRAM** (`62.572 KB` terbaca kernel setelah dikurangi reservasi memori kernel/DMA).
* **Flash Memory:** **`8 MB` SPI NOR Flash** (`8.192 KB`), terbagi dalam 7 partisi MTD:
  * `mtd0` (`128 KB`): `u-boot` (Bootloader)
  * `mtd1` (`64 KB`): `pation-table`
  * `mtd2` (`64 KB`): `product-info` (Board ID & MAC)
  * `mtd3` (`1.536 KB`): `kernel` (Linux 2.6.31)
  * `mtd4` (`6.144 KB`): `rootfs` (SquashFS, terpakai `3.584 KB`)
  * `mtd5` (`192 KB`): `config` (Konfigurasi `uclited`)
  * `mtd6` (`64 KB`): `ART` (*Atheros Radio Test* — data kalibrasi RF pabrik, pantang dihapus)

### B. Antarmuka Kabel & Catu Daya
* **Port Ethernet (2x RJ45 Fast Ethernet):**
  * **`eth0` (`LAN0 / PoE IN`):** `10/100 Mbps` Auto-MDI/MDIX + input **24V DC Passive PoE** (pin `4,5 (+)` dan `7,8 (-)`).
  * **`eth1` (`LAN1` Secondary):** `10/100 Mbps` ter-bridge langsung di `br0` (bisa dipakai mencabang kamera IP atau AP tambahan tanpa switch ekstra).
* **Konsumsi Daya Maksimal:** **~10,5 Watt** (adaptor bawaan **24V DC / 0.5A = 12W** dengan tombol *Remote Reset* di adaptor bawah, jarak kabel UTP tembaga murni mendukung hingga **60 meter**).
* **Ketahanan Fisik:** Casing plastik ASA outdoor **IPX5** tahan cuaca + proteksi petir **15 kV ESD** & **6000V Lightning Protection**.

### C. Radio RF, Power Amplifier, & Antena
* **Pita Frekuensi:** **Single-Band `2.4 GHz` Murni** (`2.412 – 2.472 GHz`, tidak memiliki radio `5 GHz`).
* **Konfigurasi MIMO:** **2T2R (`2x2:2` Dual-Stream MIMO)** — Polarisasi ganda Vertikal + Horizontal (`txchainmask=3`, `rxchainmask=3`).
* **Antena Internal:** **Dual-Polarized `12 dBi` Directional Patch Array**
  * **Sudut Pancaran (*Beamwidth*):** **`60°` Horizontal (H-Plane) × `30°` Vertikal (E-Plane)**.
* **Daya Pancar Maksimal (Transmit Power):**
  * **Maksimal Fisik Chip PA (*Hardware Max*):** **`30 dBm` (`1.000 mW` / `1 Watt` conducted)** → menghasilkan hingga **`42 dBm EIRP`** bila ditambahkan antena `12 dBi` (hanya terbuka penuh jika Region diset ke **`Test Mode`** atau pembatas EIRP dimatikan).
  * **Maksimal Saat Region `Indonesia` (`CountryID: 360`):** Dikunci otomatis oleh driver di **`6 dBm` (`3 mW` conducted)** karena `6 dBm + 12 dBi antena = 18 dBm EIRP` (sesuai batas EIRP regulasi lokal).
  * **Catatan Penting untuk Ruang Server (`8 × 9 m`):** Angka **`6 dBm` conducted (`18 dBm EIRP`)** justru **sudah setara dengan pancaran efektif router indoor standar** (`13 dBm` + antena `5 dBi` = `18 dBm EIRP`), sehingga di dalam ruangan tertutup `8 × 9 m` sinyalnya sudah penuh dan bersih tanpa pantulan berlebihan (*multipath*). Jika suatu saat ingin dinaikkan ke `14–20 dBm` untuk tembus banyak tembok/outdoor, ubah Region ke **`Test Mode`**.

---

## 3. Batas Maksimal Bandwidth & Kapasitas Perangkat (Klien)

### A. Batas Kecepatan (Throughput)

| Parameter Kecepatan | Mode `20 MHz` (Rekomendasi) | Mode `40 MHz` (Maksimal Kertas) |
|---|---|---|
| **Kecepatan Link Radio (PHY Rate)** | **`144,4 Mbps`** (MCS15, Short GI) | **`300 Mbps`** (MCS15, Short GI) |
| **Batas Fisik Port Kabel (`eth0` 100M)** | `~94 Mbps` | **`~94 Mbps`** *(Bottleneck kabel Fast Ethernet)* |
| **Kecepatan Internet Riil (TCP/IP Wi-Fi)** | **`65 – 80 Mbps` total** | **`85 – 94 Mbps` total** *(rawan interferensi 2.4G)* |

> Karena port `LAN0` bertipe **Fast Ethernet (`100 Mbps`)**, kecepatan internet total yang melewati CPE220 secara fisik tidak akan pernah melebihi **`~94 Mbps`**, berapa pun link rate Wi-Fi-nya. Penggunaan **`20 MHz`** sangat disarankan agar kanal bersih dan ping stabil.

### B. Batas Maksimal Koneksi Perangkat (Klien Wi-Fi)

Meskipun konfigurasi internal `hostapd` menulis `max_num_sta=256`, keterbatasan utama CPE220 berada pada **satu radio 2.4 GHz (`CSMA/CA half-duplex airtime`)** dan **RAM `64 MB`**:

| Kategori Beban | Jumlah Perangkat Aktif Bersamaan | Perilaku di Lapangan |
|---|---|---|
| **1. Optimal / Sangat Lancar** | **`1 – 30 perangkat`** | **Zona terbaik.** Browsing, YouTube, ujian berbasis HP, dan kerja laptop berjalan mulus dengan ping rendah (`< 10 ms` lokal). |
| **2. Menengah / Aman** | **`30 – 40 perangkat`** | Masih stabil untuk pemakaian campuran (WA, web sekolah, dokumen). Kecepatan per user berbagi rata dari ~70 Mbps total. |
| **3. Padat / Mulai Antre** | **`40 – 50 perangkat`** | Airtime 2.4 GHz mulai penuh; jika banyak yang *streaming* bersamaan, ping mulai naik ke `50–150 ms`. |
| **4. Titik Jenuh (*Overload*)** | **`> 50 perangkat`** | Tidak disarankan untuk Wi-Fi HP/laptop (`MAXtream OFF`). Klien baru mulai lambat mendapat respons atau terputus (*disassociate*). |

*(Catatan: Jika dipakai sebagai Base Station outdoor antar-antena CPE TP-Link dengan protokol TDMA **`MAXtream ON`**, unit ini sanggup menahan sekitar `40–60` klien CPE dengan lebih rapi, namun HP dan laptop biasa tidak akan bisa terhubung).*

---

## 4. Ringkasan Setelan Terbaik di Ruang Server (`8 × 9 m`)

1. **Operation Mode:** `Access Point` (Bridge murni `br0` — beban DHCP & routing ditanggung penuh oleh MikroTik `RB750Gr3` sehingga CPU 560 MHz & RAM 64 MB CPE220 tetap dingin dan awet).
2. **Channel Width:** `20 MHz` (`144.4 Mbps` link rate, bebas tabrakan spektrum).
3. **Channel:** `1` (`2412 MHz`) atau `11` (`2462 MHz`).
4. **Tx Power:** Biarkan `6 dBm` (`18 dBm EIRP` pada Region Indonesia) — atau jika menggunakan *Test Mode*, batasi di `12–15 dBm` saja untuk dalam ruangan.
5. **Distance:** `0.1 km` (`100 meter`, saat ini di driver sudah tercatat `get_distance:100`).
6. **MAXtream:** `Disable` (`OFF`).
7. **Ping Watchdog:** `Enable` ke `10.10.10.1` (`Interval 300s`, `Startup Delay 300s`, `Fail Count 3`).
