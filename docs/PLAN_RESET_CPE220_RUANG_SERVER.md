# Rencana Set Ulang & Optimasi TP-Link CPE220 v2.0 (Ruang Server)

**Status:** Perencanaan (`/plan` — belum dieksekusi).  
**Perangkat:** TP-Link `CPE220 v2.0` (`10.10.10.5`, MAC `50:c7:bf:65:7a:1e`) di port `Gi1/0/6` Switch TP-Link `TL-SG3210` (`10.10.10.3`).  
**Posisi Fisik:** Pojok ruang server (`8 × 9 m`), tinggi `~2,5 m`, menghadap `60°` ke dalam ruangan.

---

## 1. Masalah Saat Ini & Langkah Pemulihan Awal

1. **Web UI Hang:** HTTPS (`:443`) reset/timeout dan API `/data/lan.json` timeout meskipun ping (`10.10.10.5`) masih hidup.
2. **Langkah 1 (Power-Cycle PoE):**
   - Cabut kabel/adaptor **Passive PoE** `CPE220` di ruang server selama ±10 detik, lalu colok kembali.
   - Uji akses Web UI (`https://10.10.10.5`) dengan kredensial admin.
   - Jika setelah power-cycle tetap tidak bisa login, lakukan **factory reset** via tombol reset di adaptor PoE / unit CPE220 (`10–15 detik`), lalu konfigurasi ulang dari IP default (`192.168.0.254`).

---

## 2. Peran & Target Konfigurasi (Final dari Beng)

- **Mode:** **Access Point Murni (Bridge)**, **tanpa VLAN** (`VLAN 1 Untagged` di `Gi1/0/6`, langsung ke `ether2-PPPOE` / `dhcp_LAN_Server`).
- **SSID:** **`NU_DARUSSALAM`** (`2.4 GHz`)
- **Keamanan / Password:** WPA2-PSK (`AES`) — **`indonesia45`**
- **TP-Link `Gi1/0/6`:** Tetap `PVID 1`, `VLAN 1 Untagged` (tidak perlu `VLAN 20`), cukup ubah deskripsi port menjadi `AP-CPE220-SERVER`.

---

## 3. Optimasi Radio Pharos OS untuk Ruang Tertutup `8 × 9 m`

Karena posisi di pojok tinggi `2,5 m` dengan antena directional `60°` menyapu ruangan `8 × 9 m` (jarak diagonal maksimal `~12 m`), setelan outdoor bawaan **tidak cocok** dan harus diturunkan:

1. **Mode Wireless:** `Access Point`
2. **TP-Link MAXtream (TDMA):** **DISABLE (OFF)** — wajib mati agar HP/laptop standar bisa terhubung normal.
3. **Band & Channel Width:** `2.4 GHz (802.11b/g/n)` — **Channel Width `20 MHz`** (stabil dan tidak memakan 2/3 spektrum 2.4G).
4. **Channel:** Pilih **`1`, `6`, atau `11`** yang paling kosong dari AP ruang sebelah (`GGC-01` = `6`, `GGC-02` = `1`, `GGC-03` = `11`).
5. **Transmit Power (Tx Power):** Turunkan ke **`12–15 dBm`** (jangan `27–30 dBm`).
   - Di ruang `8 × 9 m`, daya terlalu besar memicu pantulan sinyal (*multipath*) dan membuat HP mengira sinyal penuh padahal daya balik HP lemah (*asymmetric link*).
6. **Distance Setting:** Set minimum (**`0.1 km`** / **`Auto`**).
7. **IP Manajemen:** Tetapkan statik **`10.10.10.5/23`**, Gateway `10.10.10.1`, DNS `10.10.10.1`.

---

## 4. Kerapian Switch & Inventaris Setelah Selesai

2. **Switch TP-Link `TL-SG3210` (`10.10.10.3`):**
   - Ubah deskripsi port `Gi1/0/6` dari `OLT-MGMT` menjadi `AP-CPE220-SERVER` (tetap `VLAN 1 Untagged`, tanpa VLAN tambahan).
3. **Inventaris (`inventory/devices.json`):**
   - Perbarui `role`, `status_note`, `channel`, dan `vlan` pada entri `CPE220`.
