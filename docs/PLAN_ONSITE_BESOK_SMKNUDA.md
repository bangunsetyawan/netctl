# Plan Final Perbaikan Onsite — Persiapan Ujian & Rapikan Rak Server
**SMK NU Darussalam, Srono, Banyuwangi**
*Diperbarui: 22 November 2026 | Acuan: Keputusan Final (HTB Pondok tetap di `ether3`, OLT tetap di TP-Link Port 2, `ether5` kosong)*

---

## 1. Susunan 5 Port MikroTik RB750Gr3 (`10.10.10.1`) — Tetap Aman, Nol Ubah Fisik
| Port RB750Gr3 | Tujuan Kabel | Segmen / Fungsi |
|---|---|---|
| **`ether1-WAN`** | Modem ZTE ISP (`192.168.1.1`, Wi-Fi OFF) | Uplink Internet `1G` |
| **`ether2-PPPOE`** | `CRS309` → `TP-Link TL-SG3210` | Server (`10.10.11.0/24`) + PPPoE OLT (`10.10.10.0/24`) |
| **`ether3-PONDOK`** | HTB Pondok (`100M Full`) | Jalur Pondok (`192.168.2.0/24`, broadcast terisolasi fisik + `4_PONDOK` `fq-codel`) |
| **`Ether4`** | Lab Komputer (20 PC + Wi-Fi Lab) | `192.168.50.0/24` (`3_LAB_KOMPUTER`) |
| **`ether5-CADANGAN`** | **KOSONG** | Port darurat / colok laptop WinBox teknisi |

---

## 2. Penataan Kabel Rak Server (`TP-Link TL-SG3210` `10.10.10.3`)
- [ ] **Cabut kabel dobel `TP-Link Gi1/0/3 → OLT HIOSO GE2`** *(hilangkan risiko loop!)*.
- [ ] **Pindah kabel Server `smknuda2` (`10.10.11.74`)** dari `TL-SF1005D` (`100M`) langsung ke **`TP-Link Gi1/0/3` (`1G`)**.
- [ ] **Tarik `MikroTik RB941`** dari rak server (pulangkan ke Lab TKJ bersama `RB750Gr2` yang `ether1`-nya di-disable & dilakban).
- [ ] **Cek kabel misterius di `TP-Link Gi1/0/8` (`LinkUp 10M Full`)** — cabut jika tidak terpakai.
- [ ] **Cek perangkat `10.10.10.5`** (`50:c7:bf:65:7a:1e` di `TL-SF1005D` / `Gi1/0/6`) — jika tidak dipakai, colok `OLT MGMT` (`10.10.10.4`) langsung ke `Gi1/0/6` dan pensiunkan `TL-SF1005D`.
- [ ] **Susunan target port `TP-Link TL-SG3210`:**
  - `Gi1/0/1`: Uplink **CRS309** (`1G`) — *Trusted DHCP Snooping*
  - `Gi1/0/2`: **OLT HIOSO `GE1`** (`1G`) — pasang `storm-control`
  - `Gi1/0/3`: Server **`smknuda2`** (`10.10.11.74`, `1G`)
  - `Gi1/0/4`: Router **`ujian4`** (`siakanuda@net`, opsional / pembanding A/B)
  - `Gi1/0/5`: Server **`siakanuda2`** (`10.10.11.59`, `1G`) — **cabut** `storm-control` & `RSTP`
  - `Gi1/0/6`: **`OLT MGMT`** (`10.10.10.4`, atau via `TL-SF1005D` jika `10.10.10.5` masih dipakai)
- [ ] **Setelah kabel rapi (bisa remote):** tambah `description` semua port TP-Link, rapikan `storm-control` hanya di Port 2, aktifkan `DHCP Snooping` (Trusted hanya Port 1).

---

## 3. Penyelesaian 9 Router Ujian GGC-Link (`GGC-01` s.d. `GGC-09`)
Secret PPPoE `GGC-01` s.d. `GGC-09` (`SMK_50`, IP `.101–.109`) sudah siap 100% di MikroTik!
- **Sudah Beres Master Config (4 ruang):**
  - `GGC-03` (`RUANG_3`), `GGC-04` (`RUANG_4`), `GGC-06` (`RUANG_6`) — **AKTIF & SINKRON**.
  - `GGC-02` (`RUANG_2`) — **cek colokan listrik di kelas** (tercatat Down sejak 09:56).
- **Tinggal Pasang & Tembak `ggc_tool.py` (5 ruang):**
  - [ ] **`GGC-01`** (`.101`, `RUANG_1` / `RUANG_1_5G`, Ch `6` / `149`) — rencana pakai GGC-Link eks Kantor SMK
  - [ ] **`GGC-05`** (`.105`, `RUANG_5` / `RUANG_5_5G`, Ch `11` / `36`)
  - [ ] **`GGC-07`** (`.107`, `RUANG_7` / `RUANG_7_5G`, Ch `1` / `44`)
  - [ ] **`GGC-08`** (`.108`, `RUANG_8` / `RUANG_8_5G`, Ch `6` / `157`)
  - [ ] **`GGC-09`** (`.109`, `RUANG_9` / `RUANG_9_5G`, Ch `11` / `36`)
- [ ] Setelah 5 router online: rename nama ONU-nya di OLT HIOSO agar cocok `GGC-01/05/07/08/09`.

---

## 4. Kantor SMK, Ruang Kepsek & Endpoint Lain
- [ ] **Kantor SMK (`BDCOM + RG-EW1200`):** Set WAN `RG-EW1200` ke PPPoE **`KANTOR-SMK`** (`10.10.10.110`, `SMK_100`, pass `smknuda`), DNS `10.10.10.1, 1.1.1.1`, Lease 1 jam, Client Isolation **OFF** (agar printer Wi-Fi lancar). LAN 2–4 BDCOM untuk PC/printer kabel Kantor.
- [ ] **Ruang Kepsek (`HUAWEI-01` / `smknudanet7`):** Cek adaptor 12V bila masih sering reboot di jam ramai.
- [ ] **Remote `TL-WR840N` (balik `BDCOM-02`):** Jika masih dipakai, buka Remote Management `:8080` (`255.255.255.255`) dan ubah WAN ke PPPoE (`SMK_15`/`SMK_25`).
- [ ] *(Opsional setelah ujian)* Pasang Split-DNS lokal `smknuda.my.id → 10.10.11.59` sesudah SSL lokal siap di `siakanuda2`.
