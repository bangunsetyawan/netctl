# Rencana Eksekusi Ujian ABM (3 Ruangan) — 2 Desember 2026

**Status:** Siap eksekusi — jadwal hari ini, **2 Desember 2026** (**belum dieksekusi**, menunggu aba-aba eksekusi).  
**Target:** 3 ruang fokus ujian ABM (`GGC-02`, `GGC-03`, `GGC-04`). Ruang lain (`GGC-01`, `GGC-05`, `GGC-06`, `GGC-07`, `GGC-08`) tetap di mode harian (`smknuda@net`).

---

## 1. Pemetaan Perangkat Target (`inventory/devices.json`)

| Ruang ABM | ID Unit | IP PPPoE | Port Web | Channel (2.4G / 5G) | Target SSID Baru (2.4G & 5G) |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **ABM R1** | `GGC-02` | `10.10.10.102` | `:8080` | `1 / 36` | **`ABM_R1`** |
| **ABM R2** | `GGC-03` | `10.10.10.103` | `:8080` | `11 / 44` | **`ABM_R2`** |
| **ABM R3** | `GGC-04` | `10.10.10.104` | `:8080` | `6 / 149` | **`ABM_R3`** |

---

## 2. Desain SSID Baru & Optimasi Wi-Fi

1. **Satu Nama SSID per Ruangan (2.4 GHz & 5 GHz Disatukan):**
   - Menghilangkan sufiks `-5G` / `_5G`, sehingga nama SSID di radio 2.4 GHz dan 5 GHz identik: **`ABM_R1`**, **`ABM_R2`**, **`ABM_R3`**.
   - Perangkat siswa (HP/laptop dual-band) otomatis memilih 5 GHz saat dekat router dan turun ke 2.4 GHz jika sinyal melemah.
2. **Password WPA2 Baru:**
   - Password: **`abmsukses`** (dilewatkan lewat `NETCTL_PASS` saat eksekusi).
   - Memakai nama & password baru agar profil lama tidak menyambung otomatis — seluruh peserta wajib menyambung ulang.
3. **Isolasi Mode Ujian di 3 Ruang ABM:**
   - **Slot 1 (`SSID1` — WAN1 PPPoE NAT):** **ON** dengan SSID & password baru.
   - **Slot 2 (`SSID2` — `smknuda@net` VLAN 20 Hotspot):** **OFF** khusus di `GGC-02`, `GGC-03`, `GGC-04` agar siswa tidak nyangkut ke jaringan hotspot harian.
4. **Channel, Akses Internet, & Bandwidth:**
   - Channel (`1/36`, `11/44`, `6/149`) terpisah bersih dan dipertahankan.
   - Akses internet **penuh** (firewall `[UJIAN] Blokir Internet...` tetap `disabled`) untuk aplikasi APK Exam BPPP (`id.go.kemendikdasmen.exambppp`).
   - Profil PPPoE `SMK_50` (`50M/50M`, Burst `75M/75M`, `fq-codel-pppoe`) pada masing-masing GGC cukup untuk ±23 siswa per ruang (69 siswa / 3 ruang).

---

## 3. Perintah Eksekusi Siap Pakai (di `smknuda2`)

> Jalankan tanpa `--apply` terlebih dahulu untuk verifikasi *dry-run*.

### A. Aktifkan SSID Baru (`Slot 1` ON, 2.4G & 5G satu nama, Password Baru)
```bash
cd /home/smknuda2/mikrotik-smk
export NETCTL_PASS="abmsukses"

# 1. Set SSID1 & Password baru untuk masing-masing ruang
python3 tools/netctl.py ssid --slot 1 --name24 "ABM_R1" --name5 "ABM_R1" --enable on --password-env NETCTL_PASS GGC-02 --apply
python3 tools/netctl.py ssid --slot 1 --name24 "ABM_R2" --name5 "ABM_R2" --enable on --password-env NETCTL_PASS GGC-03 --apply
python3 tools/netctl.py ssid --slot 1 --name24 "ABM_R3" --name5 "ABM_R3" --enable on --password-env NETCTL_PASS GGC-04 --apply

# 2. Matikan SSID2 (smknuda@net) khusus di 3 ruang ABM
python3 tools/netctl.py ssid --slot 2 --enable off GGC-02 GGC-03 GGC-04 --apply

# 3. Verifikasi hasil live
python3 tools/netctl.py drift
unset NETCTL_PASS
```

### B. Rollback ke Mode Harian Setelah Ujian ABM Selesai
```bash
cd /home/smknuda2/mikrotik-smk

# Kembalikan ke mode harian (SSID2 smknuda@net ON, SSID1 OFF)
python3 tools/netctl.py mode harian GGC-02 GGC-03 GGC-04 --apply

# (Opsional) Kembalikan nama SSID1 ke standar RUANG_2..4
python3 tools/netctl.py sync GGC-02 GGC-03 GGC-04 --apply
```
