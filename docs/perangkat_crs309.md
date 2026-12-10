# Perangkat 2: MikroTik Cloud Router Switch CRS309 (CRS309-1G-8S+IN)

**Peran dalam Jaringan:** Core Fiber Distribution Switch / Aggregator Backbone  
**Posisi Topologi:** Berada persis di bawah Router Utama MikroTik RB750Gr3  
**Status Audit:** Terkonfirmasi Aktif di Rak Server

---

## 1. Identitas Hardware & Peran Strategis

* **Model:** MikroTik CRS309-1G-8S+IN
* **Karakteristik Fisik:** 1x Port Gigabit Ethernet (RJ45) + **8x Slot SFP+ (10G)**
* **Sistem:** SwOS / RouterOS L2 Hardware Offloaded Switching
* **Peran Kunci:** Sebagai tulang punggung (*backbone*) agregasi data berkecepatan tinggi antarsektor sekolah (mendistribusikan jalur ke Switch TP-Link dan Gedung Kantor).

---

## 2. Pemetaan Port Berdasarkan Topologi Riil

Sesuai diagram visual lapangan:

```
                      [MikroTik RB750Gr3 (ether2)]
                                   │ (Kabel Merah)
                                   ▼
                   ┌──────────────────────────────┐
                   │    MIKROTIK CRS309 1G 8S     │
                   └──────┬────────────────┬──────┘
                          │                │
            (Kabel Merah) │                │ (Kabel Hijau: LAN JALUR KANTOR-SMK)
                          ▼                ▼
                [TP-Link TL-SG3210]   [MikroTik RB941 Switch Mode]
                   (Port 10 SFP)                   ├── [PC KANTOR]
                                                   └── [TENDA AC 6 (Wi-Fi Kantor)]
```

| Port CRS309 | Tipe Interface | Terhubung Ke | Keterangan & Fungsi |
|---|:---:|---|---|
| **Port ETH / SFP In** | 1G RJ45 / SFP | **MikroTik RB750Gr3 (ether2)** | Jalur masukan utama (Uplink dari router core) |
| **Port SFP Out 1** | SFP (Optik/DAC) | **TP-Link TL-SG3210 (Port 10 SFP)** | Uplink utama ke switch distribusi lab & OLT |
| **Port RJ45 / SFP Out 2** | RJ45 / SFP | **MikroTik RB941-2nD (Kantor)** | Kabel Hijau (*LAN JALUR KANTOR-SMK*) |
| **Slot SFP+ 3 s/d 8** | SFP+ (10G/1G) | *Tersedia / Cadangan Ekspansi* | Siap digunakan untuk ekspansi fiber optik langsung antargedung |

---

## 3. Distribusi Jalur Kantor via CRS309

Jalur Kantor SMK ditarik langsung dari CRS309 menggunakan kabel hijau menuju sub-switch **MikroTik RB941 (hAP lite)** yang difungsikan dalam mode switch:
1. **PC Kantor:** Terhubung via kabel LAN RJ45 ke RB941 untuk administrasi sekolah / TU.
2. **Wi-Fi Kantor:** Dipancarkan oleh **Tenda AC6** yang ditancapkan ke port RB941.

---

## 4. Evaluasi Stabilitas & Catatan Rapat

1. **Pemisahan Jalur Kantor dari Jalur Lab/OLT:**
   * Desain ini **sangat cerdas dan stabil**: Jalur Kantor ditarik langsung dari CRS309 tanpa menumpang di Switch TP-Link. Dengan demikian, jika lab komputer sedang ujian CBT atau port switch TP-Link mengalami broadcast storm, komputer kantor dan Wi-Fi TU tetap berjalan lancar tanpa terganggu.
2. **Optimasi Mode Switching:**
   * Pastikan interface di CRS309 berjalan dengan *Hardware Offloading* (`hw=yes` pada bridge) jika menggunakan RouterOS, atau gunakan sistem **SwOS** agar latency switching mendekati 0 milidetik.
