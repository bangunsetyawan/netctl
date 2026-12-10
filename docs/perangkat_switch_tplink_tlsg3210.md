# Perangkat 3: Switch TP-Link JetStream TL-SG3210

**Peran dalam Jaringan:** L2 Managed Distribution Switch (Aggregator Lab, AP, & OLT)  
**Posisi Topologi:** Terhubung dari CRS309 via Port SFP 10  
**Dokumen Referensi:** [sysConfigBackup.cfg](file:///F:/MIKROTIK-SMK/sysConfigBackup.cfg)

---

## 1. Identitas & Spesifikasi Perangkat

* **Model Hardware:** TP-Link JetStream TL-SG3210
* **Tipe:** 8-Port Pure Gigabit RJ45 + 2 SFP Uplink
* **IP Management:** `10.10.10.3/23` (IP Sekunder: `192.168.0.1/24`)
* **Default Gateway:** `10.10.10.1`

---

## 2. Pemetaan Port Berdasarkan Topologi Riil Lapangan

Berdasarkan diagram visual teknis sekolah:

```
                            [Dari CRS309 (Kabel Merah)]
                                         │
                                         ▼
                             [TP-Link TL-SG3210]
                                (Port 10 SFP)
        ┌───────────────────┬────────────┴─────────────┬────────────────────┐
        │                   │                          │                    │
  (Ports 1-4)         (Port 5, 6, 7)              (Port LAN)           (Port LAN)
        │                   │                          │                    │
        ▼                   ▼                          ▼                    ▼
   [Cadangan]        [OLT HIOSO HA7302CST]       [LAB KOMPUTER]     [RB941 Switch Mode]
                   (GE 1, GE 2, & MGMT)             (20 PC)                 ├── [CPE220 TP-Link]
                                                                            └── [Archer C54]
```

| Port Switch | Tipe Fisik | Terhubung Ke | Keterangan & Proteksi Aktif |
|---|:---:|---|---|
| **Port 1/0/1 - 4** | 1G RJ45 | Port Akses / Cadangan | VLAN 1 Default |
| **Port 1/0/5** | 1G RJ45 | **OLT HIOSO (Uplink GE 1)** | **Storm-Control 10 Mbps + RSTP** |
| **Port 1/0/6** | 1G RJ45 | **OLT HIOSO (Uplink GE 2)** | **Storm-Control 10 Mbps + RSTP** |
| **Port 1/0/7** | 1G RJ45 | **OLT HIOSO (Port MGMT)** | **Storm-Control 10 Mbps + RSTP** |
| **Port 1/0/8 (atau 4)** | 1G RJ45 | **LAN LAB KOMPUTER (20 PC)** | Jalur kabel UTP Gigabit murni ke client lab |
| **Port Akses AP** | 1G RJ45 | **MikroTik RB941 (Switch Mode)** | Mengalirkan bandwidth ke CPE220 & Archer C54 |
| **Port 1/0/10** | 1G SFP | **MikroTik CRS309** | **Jalur Uplink Utama (Fiber/DAC SFP)** |

---

## 3. Rahasia di Balik Konfigurasi Storm-Control (Port 5, 6, 7)

Kini terungkap dengan sangat jelas mengapa pada file [sysConfigBackup.cfg](file:///F:/MIKROTIK-SMK/sysConfigBackup.cfg) terdapat perintah:
```text
interface gigabitEthernet 1/0/5
  storm-control broadcast 10240
  storm-control multicast 10240
```
* **Alasan Teknis:** Port 5, 6, dan 7 terhubung langsung ke **OLT HIOSO**. Di bawah OLT terdapat 20 unit router klien nirkabel. Proteksi storm-control 10 Mbps ini sangat krusial untuk mencegah "badai broadcast" dari router klien (misalnya jika ada router klien yang loop atau terkena virus) agar tidak merembet melumpuhkan switch core sekolah.

---

## 4. Evaluasi Stabilitas & Catatan Rapat

1. **Jalur Lab Komputer 20 PC:**
   * Lab komputer dilayani langsung via kabel LAN dari switch gigabit ini. Ini pilihan terbaik untuk ujian CBT (Computer Based Test) karena kabel LAN memberikan latensi rendah (<1 ms) dan kestabilan 100% tanpa risiko interferensi Wi-Fi.
2. **Penerapan VLAN Terisolasi untuk Lab:**
   * Di rapat tahap awal ini, pertimbangkan untuk membuat **VLAN khusus Lab** (misal VLAN 50) agar trafik siswa di lab tidak bisa membobol IP manajemen switch (`10.10.10.3`) maupun OLT (`10.10.10.4`).
