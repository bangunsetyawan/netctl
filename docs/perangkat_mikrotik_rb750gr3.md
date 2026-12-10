# Perangkat 1: MikroTik Core Router RB750Gr3 (hEX)

**Peran dalam Jaringan:** Router Utama / Gateway Internet / PPPoE Core Server & Bandwidth Manager  
**Posisi Topologi:** Titik masuk utama dari Modem ISP (ZTE F670L)  
**Dokumen Referensi:** [conf23-10-26.rsc](file:///F:/MIKROTIK-SMK/conf23-10-26.rsc)

---

## 1. Identitas Hardware & Sistem

* **Model:** MikroTik RouterBOARD RB750Gr3 (hEX)
* **Serial Number:** `HDF08QYRPX1` | **OS:** RouterOS `v7.18.2`
* **CPU:** MediaTek MT7621A Dual-Core 880 MHz (4 Threads) + RAM 256 MB.
* **Peran Utama:** Pintu gerbang (*default gateway*) seluruh internet sekolah, server PPPoE, server DHCP, firewall filter, NAT, dan manajemen limitasi bandwidth (*Queues*).

---

## 2. Pemetaan Port Fisik Berdasarkan Topologi Riil

Berdasarkan diagram teknis visual sekolah:

```
[ISP ZTE F670L] ──(LAN)──> [Port 1 / ether1-WAN]
                                │
                        [MikroTik RB750Gr3]
                       ┌────────┴────────┐
                       ▼                 ▼
             [Port 2 / ether2]   [Port 3 / ether3]
                     │                   │
                     ▼                   ▼
           [CRS309 1G 8S Core]     [HTB Converter] ──> Jalur Pondok
```

| Port Fisik | Nama Interface | IP Address / Subnet | Target Sambungan Riil | Keterangan |
|---|---|---|---|---|
| **Port 1** | `ether1-WAN` | `192.168.1.2/24` | **Modem ISP Lokal (ZTE F670L)** | Gateway: `192.168.1.1` (Kabel Biru) |
| **Port 2** | `ether2-PPPOE` | `10.10.10.1/23` (`proxy-arp`) | **MikroTik CRS309-1G-8S** | Jalur distribusi utama kabel merah |
| **Port 3** | `ether3-PONDOK` | `192.168.2.1/24` | **HTB Converter (LAN ke Fiber)** | Jalur khusus Asrama/Pondok |
| **Port 4** | `Ether4-CADANGAN` | `192.168.50.1/24` | Cadangan Lab / Jalur Khusus | Subnet Lab terpisah di config |
| **Port 5** | `ether5-CADANGAN` | - | Cadangan Bebas | Siap untuk ISP 2 / Failover |

---

## 3. Konfigurasi Layanan Aktif

* **PPPoE Server (`service_pppoesmknuda`):** Berjalan di `ether2-PPPOE` dengan pool `10.10.10.11 - 10.10.10.254`.
* **DHCP Server Utama:** Pool `10.10.11.1 - 10.10.11.254` melayani perangkat switch, OLT, dan klien kabel LAN.
* **DHCP Pondok:** Pool `192.168.2.10 - 192.168.2.254` keluar via Port 3 HTB.
* **DNS Caching:** `10.10.10.1` aktif dengan upstream `8.8.8.8` dan `1.1.1.1`.

---

## 4. Evaluasi Stabilitas & Catatan Rapat

1. **Jalur Utama ke CRS309:**
   * Di diagram terkonfirmasi jelas bahwa kabel merah dari `ether2` masuk ke **CRS309-1G-8S**. Ini arsitektur yang sangat bagus karena beban routing dipegang RB750Gr3, sedangkan beban distribusi switching dioper ke CRS309.
2. **Aktivasi Fasttrack:**
   * Sangat disarankan mengaktifkan rule fasttrack di Firewall Filter baris 93 agar beban CPU RB750Gr3 tidak melonjak saat puluhan PC Lab dan AP Wi-Fi aktif bersamaan.
3. **Manajemen Bandwidth Pondok (ether3):**
   * Jalur HTB Pondok sudah memiliki alokasi subnet terpisah (`192.168.2.0/24`), sehingga aktivitas santri/asrama tidak akan mengganggu jaringan operasional sekolah dan ujian lab.
