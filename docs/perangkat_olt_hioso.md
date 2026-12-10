# Perangkat 4: OLT Fiber Optik HIOSO HA7302CST & Pasif Optik (OTB, ODC, ODP)

**Peran dalam Jaringan:** Pusat Distribusi Jaringan Kabel Fiber Optik (PON Core)  
**Posisi Topologi:** Terhubung dari Switch TP-Link TL-SG3210 ke Jaringan Klien Ruang Kelas & Kantor  
**Dokumen Referensi:** [dokumentasi_infrastruktur_jaringan_smknuda.md](file:///F:/MIKROTIK-SMK/dokumentasi_infrastruktur_jaringan_smknuda.md)

---

## 1. Identitas & Spesifikasi Perangkat OLT

* **Model Hardware:** HIOSO HA7302CST (2-Port EPON OLT)
* **IP Management:** `10.10.10.4` | **Web Port:** 80
* **Kapasitas Port PON:** 2 Port EPON (Masing-masing 1.25 Gbps simetris)
* **Kapasitas Uplink:** Port GE 1 & GE 2 Gigabit Ethernet + Port MGMT

---

## 2. Pemetaan Port & Alur Distribusi Optik Riil

Berdasarkan diagram visual teknis sekolah:

```
                  [Switch TP-Link TL-SG3210]
                  (Port 5, 6, 7 - Kabel Merah)
                               │
                               ▼
                   ┌───────────────────────┐
                   │  OLT HIOSO HA7302CST  │
                   └───────┬───────┬───────┘
                           │       │
             (Kabel Kuning)│       │(Kabel Kuning Langsung)
                           ▼       ▼
                     [PON 1]       [PON 2]
                        │             │
                        ▼             ▼
                  [OTB 24 Core]     [ODC]
                        │             │
                        ▼             ├──> [ODP 1] ──> Router 3, Router 4
                      [ODC]           ├──> [ODP 2] ──> Router 5
                        │             └──> [ODP 3] ──> Router 6, Router 7, Router 7+
                        ▼
                      [ODP]
                        │
                        ├──> [Router 1 (Ruang 1)]
                        └──> [Router 2 (Ruang 2)]
```

### A. Jalur Port PON 1 (Jalur Terminating Box OTB):
* **Alur:** `OLT PON 1` ──> **OTB 24 Core** (Rak Patch Optik Biru SC/UPC) ──> **ODC** (Kotak Distribusi Luar) ──> **ODP** (Splitter 1:8) ──> **Router 1 & Router 2** (serta ekspansi Ruang 1 s/d 5).
* **Fungsi OTB 24 Core:** Sebagai panel terminasi dan perapian kabel multi-core dari ruang server menuju tiang distribusi utama.

### B. Jalur Port PON 2 (Jalur Langsung ke ODC Luar):
* **Alur:** `OLT PON 2` (langsung tanpa OTB) ──> **ODC** ──> Dipecah ke 3 ODP:
  * **ODP 1:** Melayani **Router 3 & Router 4**.
  * **ODP 2:** Melayani **Router 5**.
  * **ODP 3:** Melayani **Router 6 & Router 7 (serta router cadangan)**.

---

## 3. Evaluasi Stabilitas & Catatan Rapat

1. **Keseimbangan Beban Antara PON 1 dan PON 2:**
   * Di lapangan, PON 2 melayani lebih banyak cabang ODP (ODP 1, 2, dan 3) sedangkan PON 1 melalui OTB 24 Core. Ini pembagian yang sangat baik untuk menghindari penumpukan kabel di satu titik.
2. **Kualitas Redaman Sinyal (Optical Budget):**
   * Penggunaan splitter pasif rasio `1:8` di tiap ODP memangkas daya optik rata-rata sebesar `~9.5 s/d 10.5 dB`.
   * Karena output OLT adalah `+2.5 s/d +4 dBm`, redaman yang sampai ke router klien berada pada kisaran **`-15 dBm s/d -22 dBm`**. Nilai ini masuk kategori **sangat sempurna dan stabil** untuk layanan internet sekolah.
3. **Penyempurnaan Jalur PON 2 ke OTB:**
   * Di masa mendatang, jika ada sisa slot kosong di OTB 24 Core, disarankan jalur PON 2 juga dilewatkan ke panel OTB agar kabel kuning tidak langsung menggantung keluar gedung tanpa pengaman.
