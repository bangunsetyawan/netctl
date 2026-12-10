# SOP Operasional Jaringan SMK NU Darussalam (`mikrotik-smk`)

**Pemilik:** Bangun Setyawan (**Beng**) | **Workstation:** `nomena` (`/home/nomena/projects/mikrotik-smk/`) | **Server Ops 24/7:** `smknuda2` (`10.10.11.74` / Tailscale `100.98.131.115`, `/home/smknuda2/mikrotik-smk/`, PWA `:8088`)

---

## 1. Akses Inti & Sumber Data
- **MikroTik Core `RB750Gr3`:** `ssh admin@10.10.10.1` (RouterOS v7, key SSH aktif; user Mus: `muse@10.10.10.1`).
- **MikroTik Core Switch `CRS309`:** `ssh admin@10.10.10.2`.
- **Switch Distribusi `TP-Link TL-SG3210`:** `10.10.10.3` (via `tools/tplink_cli.py`).
- **OLT EPON `HIOSO HA7302CST`:** `10.10.10.4` (via `tools/olt_telemetry.py`).
- **Single Source of Truth:** `inventory/devices.json` (daftar lengkap perangkat, IP, port OLT, MAC, channel, SSID).
- **Kredensial:** `.env` (`chmod 600`, **jangan pernah ditampilkan mentah di chat**).

---

## 2. Deklarasi Tools Final (`tools/`)
Seluruh skrip di `tools/` sudah stabil dan mencakup semua perangkat jaringan sekolah. **Selalu gunakan tools berikut terlebih dahulu sebelum menulis skrip baru:**

| Tool | Fungsi Utama | Contoh Perintah |
| :--- | :--- | :--- |
| `tools/netctl.py` | Kontrol utama `RB750Gr3`, `GGC-01..08`, mode ujian/harian, queue `4_PONDOK`, & telemetry | `python3 tools/netctl.py drift`<br>`python3 tools/netctl.py mode ujian all --apply`<br>`python3 tools/netctl.py mode harian all --apply`<br>`python3 tools/netctl.py pondok status \| kbm --apply \| normal --apply`<br>`python3 tools/netctl.py sync all --apply`<br>`python3 tools/netctl.py telemetry report --hours 24` |
| `tools/pw_tool.py` | Audit & kontrol ONT XP80DB (`PW-01` Ruang 9 & `PW-02`) | `python3 tools/pw_tool.py status PW-01`<br>`python3 tools/pw_tool.py mode ujian\|harian PW-01 --apply` |
| `tools/olt_telemetry.py` | Cek redaman optik Rx Power (dBm) & status semua ONU di OLT HIOSO | `python3 tools/olt_telemetry.py` |
| `tools/tplink_cli.py` | Eksekusi perintah CLI ke Switch TP-Link `10.10.10.3` | `python3 tools/tplink_cli.py "show interface status"` |
| `tools/fleet_audit.py` | Audit cepat armada router | `python3 tools/fleet_audit.py` |
| `tools/generate_poster_ujian.py` | Generator Poster A4 PDF Wi-Fi Ujian (9 ruang) | `python3 tools/generate_poster_ujian.py` |

*Utilitas internal:* `config.py` (loader `.env`), `telemetry_db.py` (SQLite `data/telemetry.db`), `ggc_tool.py`, `ggc_vlan20_helper.py`.

---

## 3. Aturan Pantangan Keras
1. **Jangan sentuh `siakanuda2` (`10.10.11.59`)** dalam konteks operasi jaringan/MikroTik (kecuali ada perintah eksplisit terpisah dari Beng).
2. **Dilarang disable/hapus user `SERVER`, `admin`, `muse`**, atau `/user ssh-keys` di `RB750Gr3` & `CRS309` (`SERVER` adalah akun WinBox pribadi Beng).
3. **Dilarang hapus/mempersempit `ADMIN_TRUSTED` & `ether5-CADANGAN`** (`10.10.99.0/24`, `10.10.11.1–20`, `10.10.11.74`, `10.10.11.59`).
4. **Format bandwidth Simple Queue RouterOS selalu `UPLOAD/DOWNLOAD`** (misal `80M/150M` = Upload 80M, Download 150M). Jangan terbalik.
5. **Verifikasi live sebelum klaim:** selalu cek kondisi nyata (`drift`, `olt_telemetry.py`, atau SSH) sebelum & sesudah eksekusi.
6. **Dilarang aktifkan `action=reject reject-with=tcp-reset` pada traffic outbound massal port 443 (`Rule 10c`)** — memicu retry storm & CPU 98%. Gunakan `action=drop` untuk blokir internet massal (cukup `reject` di DoT 853 & `7b2` khusus `10.10.10.10:443`).
7. **Dilarang hapus WAN utama PPPoE `GGC-01..08`** (WAN1, user `GGC-01..08`) — itu akses utama ke ONT. Yang boleh dihapus hanya WAN2 ujian (`ujian1..8`, PPPoE, bitBind `000001000100`).
8. **Saat menambah WAN Bridge VLAN 20, hapus dulu WAN ujian (`ujian1..8`) kalau masih ada** — jangan tambah Bridge sebelum WAN ujian dihapus. Berlaku untuk operasi hotspot SMK Nuda Net (mode harian).
9. **Standar radio GGC-Link mode harian (hotspot SMK Nuda Net):** TxPower 2.4G = 60%, 5G = 100%; Max User 2.4G = 28–30; SSID 2.4G = `smknuda@net`, 5G = `smknuda@net_5G`, keduanya OPEN. Jangan ubah standar ini tanpa perintah Beng (sync saat ini masih memaksa 2.4G = 80% — harus diperbaiki ke 60% sebelum sync dipakai lagi).
10. **Pastikan binding SSID sesuai WAN yang dibuat:** WAN2 Bridge VLAN 20 harus `bitBind=000001000100` (hanya bit 6 & 10 = SSID2 2.4G `smknuda@net` + SSID2 5G `smknuda@net_5G`, OPEN tanpa password); WAN1 PPPoE harus sudah dilepas bit 6 & 10-nya. Verifikasi lewat `get_wan_details` sebelum & sesudah. (Terverifikasi live di GGC-01: WAN1 `111110001000`, WAN2 `000001000100`.)

---

## 4. Referensi Detail (Baca On-Demand)
Detail topologi, port fisik, queue hierarkis, dan skema Dual-PPPoE Ujian tersimpan di folder `docs/` (misal `docs/BRIEF_UPDATE_JARINGAN_DUAL_PPPOE_UJIAN_03DES2026.md`). Baca hanya saat diperlukan.
