# Master Konfigurasi Standar Endpoint Wi-Fi Kelas — GGC-Link G680L-XPON
**SMK NU Darussalam, Srono, Banyuwangi**
*Ditetapkan: 22 November 2026 | Router Acuan (Golden Master): `GGC-02` (`10.10.10.102:8080`, `RUANG_2`)*

---

## 1. Standar MikroTik RB750Gr3 (`10.10.10.1`)
* **Queue Type:** `fq-codel-pppoe` (`kind=fq-codel`, `limit=1024`, `memlimit=4MiB`, `ecn=yes`)
* **PPPoE Profile Kelas:** `SMK_50` (`50M/50M`, burst `75M/75M`, threshold `40M/40M`, burst-time `20s`, priority `6`, `change-tcp-mss=yes`, `only-one=yes`, `idle-timeout=0s`)
* **PPPoE Profile Ruang Khusus (Kantor/Server):** `SMK_100` (`100M/100M`, burst `150M/150M`, priority `5`)
* **PPPoE Secret:** Format `GGC-XX` (IP `10.10.10.1XX`), password `smknuda`

---

## 2. Standar WAN PPPoE (GGC-Link G680L-XPON)
* **WAN Connection:** `2_INTERNET_R_VID_` (PPPoE, IPv4 Only / `IPMode=1`)
* **ConnTrigger:** `AlwaysOn`
* **MTU / MRU:** `1492 / 1492`
* **NAT:** Aktif (`IsNAT=1`)
* **IPv6:** Nonaktif (mencegah delay/konflik DNS di Android)

---

## 3. Standar LAN DHCP & DNS
* **Gateway LAN:** `192.168.1.1 / 255.255.255.0`
* **DHCP Pool:** `192.168.1.2` – `192.168.1.254` (253 alamat IP)
* **Lease Time:** **`3600` detik (1 jam)** *(anti IP habis saat pergantian jam kelas)*
* **DNS Server:** **`10.10.10.1`** (Primer — Cache MikroTik ~1.8 ms), **`1.1.1.1`** (Sekunder — Cloudflare)
* **DnsServerSource:** `0` (Manual/Static)

---

## 4. Standar Radio Wireless Kelas Padat (Anti-Putus & Anti-Lag)
| Parameter | Wi-Fi 2.4 GHz | Wi-Fi 5 GHz | Fungsi Utama |
|---|---|---|---|
| **RadioStatus** | `1` (ON) | `1` (ON) | Kapasitas total 64 klien (32 + 32) |
| **SSID Format** | `RUANG_X` | `RUANG_X_5G` | Pisah band agar tidak ping-pong / penuh di 2.4G |
| **Security (Kelas)** | `None` (Open / Tanpa Password) | `None` (Open / Tanpa Password) | Akses cepat siswa/ujian *(Kantor/Khusus pakai WPA2)* |
| **Standard / Mode** | **`g,n`** *(802.11b OFF)* | **`a,n,ac`** | Buang frame 1 Mbps jadul agar *airtime* lega |
| **Channel Width** | **`20Mhz`** | **`40Mhz`** | Anti-interferensi & stabil menembus dinding |
| **Channel** | Manual non-overlap (`1 / 6 / 11`) | Manual (`36 / 44 / 149 / 157`) | Tidak saling tabrakan antar-ruangan |
| **DTIM Period** | **`3`** | **`3`** | Anti *power-save disconnect* di HP Android/iOS |
| **TxPower** | **`80%`** | **`100%`** | Chip adem & batas sinyal kelas rapi (*anti-sticky client*) |
| **Short GI (`SGI`)** | **`1` (ON)** | **`1` (ON)** | Efisiensi transmisi data ~10% |
| **U-APSD** | **`0` (OFF)** | **`0` (OFF)** | Mencegah HP putus saat layar terkunci |
| **MaxUserNum** | `32` | `32` | Batas maksimal stabil per radio |
| **VAP/Client Isolation** | **`1` (ON)** *(Khusus kelas)* | **`1` (ON)** *(Khusus kelas)* | Mencegah broadcast antar-HP & NetCut/ARP spoof *(OFF di Kantor jika ada printer Wi-Fi)* |

---

## 5. Cara Eksekusi Cepat via Helper CLI (`ggc_tool.py`)
```bash
python3 /home/nomena/projects/mikrotik-smk/ggc_tool.py <IP_ROUTER> \
  --apply --skip-dhcp --tune-class \
  --ssid24 RUANG_X --ssid5 RUANG_X_5G --open-wifi
```
*(Hapus `--skip-dhcp` jika router baru belum diset DNS `10.10.10.1, 1.1.1.1` dan Lease `3600`.)*
