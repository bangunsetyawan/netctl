# Perangkat 5: Sub-Switch, Access Point & Router Klien

**Peran dalam Jaringan:** Distribusi Tingkat Akhir (*Access Layer*) untuk Ruangan, Kantor, dan Klien Sekolah  
**Dokumen Referensi:**
* [ggclink_g680l_spesifikasi_detail.md](file:///F:/MIKROTIK-SMK/ggclink_g680l_spesifikasi_detail.md)
* [tenda_ac6_spesifikasi_detail.md](file:///F:/MIKROTIK-SMK/tenda_ac6_spesifikasi_detail.md)

---

## 1. Sub-Switch Perantara: MikroTik RB941-2nD (hAP lite)

Dalam topologi visual terungkap adanya **2 unit MikroTik RB941-2nD (hAP lite)** yang difungsikan dalam **Switch Mode**:

### A. MikroTik RB941 Jalur Kantor (Terhubung ke CRS309)
* **Kabel Masuk:** Kabel Hijau (*LAN JALUR KANTOR-SMK*) langsung dari CRS309.
* **Perangkat yang Dilayani:**
  * **PC KANTOR:** Kabel LAN ke PC administrasi / staf TU.
  * **TENDA AC 6:** Router Wi-Fi untuk area ruang kantor.
* **Fungsi:** Mengisolasi lalu lintas kantor agar terpisah langsung sejak dari backbone CRS309.

### B. MikroTik RB941 Jalur Access Point (Terhubung ke TP-Link TL-SG3210)
* **Kabel Masuk:** Kabel Merah dari port Switch TP-Link.
* **Perangkat yang Dilayani:**
  * **TP-Link CPE220:** Access Point Outdoor berkekuatan tinggi (biasanya untuk menyelimuti lapangan upacara / halaman sekolah).
  * **TP-Link Archer C54:** Access Point Dual-Band AC untuk ruangan dalam.
* **Fungsi:** Sebagai *splitter port* sekaligus isolator broadcast untuk kedua perangkat pemancar Wi-Fi.

---

## 2. Inventaris Access Point & Karakteristiknya

| Nama Perangkat | Lokasi Terpasang | Frekuensi / Tipe | Karakteristik & Rekomendasi |
|---|---|:---:|---|
| **Tenda AC6 (V5.0)** | Kantor SMK | Wi-Fi 5 AC1200 Dual-Band | Antena PA/LNA tembus dinding sangat bagus. Port fisik 100M. Mode: **Access Point Mode**. |
| **TP-Link CPE220** | Area Outdoor / Lapangan | 2.4 GHz High Power 300 Mbps | Antena directional internal 12 dBi. Tahan cuaca outdoor, ideal untuk siswa di area luar kelas. |
| **TP-Link Archer C54** | Area Indoor / Koridor | Wi-Fi 5 AC1200 Dual-Band | Desain compact, 4 antena eksternal, mendukung Multi-Mode (Router/AP/Range Extender). |

---

## 3. Jalur Khusus Pondok (HTB Media Converter)

* **Titik Awal:** Port 3 (`ether3-PONDOK`) pada MikroTik RB750Gr3.
* **Media Transmisi:** Sepasang **Media Converter HTB (LAN to Fiber 10/100M)** menggunakan 1 core kabel optik (Single Mode Simplex).
* **Ujung Penerima:** ONT / Router di lingkungan Pondok / Asrama.
* **Konfigurasi IP:** Terisolasi pada subnet `192.168.2.0/24` dengan batasan antrean Simple Queue 30 Mbps.

---

## 4. Router-Router Klien di Bawah OLT (Ruang 1 s/d Ruang 7+)

Klien di bawah OLT HIOSO menerima sinyal optik melalui jaringan kabel ODC & ODP:
* **Router 1 & Router 2:** Terhubung ke ODP jalur PON 1 (lewat OTB 24 Core).
* **Router 3, 4, 5, 6, 7:** Terhubung ke ODP 1, ODP 2, dan ODP 3 pada jalur PON 2.
* **Unit Teruji:** Termasuk **GGC LINK G680L-XPON** (Full Gigabit AC1200, SoC ZTE) dengan akun `pppoe-smknudanet2`.

---

## 5. Evaluasi Stabilitas & Catatan Rapat

1. **Konfigurasi RB941 Switch Mode:**
   * Di kedua unit RB941 hAP lite, pastikan semua port di-bridge dengan opsi **Hardware Offloading** aktif, dan matikan DHCP Server di kedua unit ini agar tidak terjadi *DHCP Rogue* (bentrok pembagian IP).
2. **Kanal Nirkabel (SSID Management):**
   * Karena terdapat Tenda AC6, Archer C54, dan CPE220, alokasikan channel 2.4 GHz yang tidak saling tumpang tindih:
     * CPE220 (Outdoor): **Channel 1**
     * Tenda AC6 (Kantor): **Channel 6**
     * Archer C54 (Indoor): **Channel 11**
3. **Pemisahan SSID Guru vs Siswa:**
   * Di rapat ini, kita bisa merancang SSID khusus guru dengan prioritas bandwidth, dan SSID siswa dengan batas kuota/jam belajar.
