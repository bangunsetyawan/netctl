# BRIEF KHUSUS MUS — OPERASI MIKROTIK (`RB750Gr3`) DI `netctl`

- **Target Perangkat:** MikroTik Core Router `RB750Gr3` (`750Gr3-Server`, `10.10.10.1`, RouterOS `v7.25`)
- **Mandor Utama:** Bangun Setyawan (**Beng**)
- **Tanggal Verifikasi Live:** 05 Desember 2026 (`07:05 WIB`)
- **Akses Mus:** SSH ke `smknuda2` (`10.10.11.74` / Tailscale `100.98.131.115`) lalu `cd /home/smknuda2/mikrotik-smk` atau SSH langsung `ssh muse@10.10.10.1` / `ssh admin@10.10.10.1`

---

## 1. Status Live Firewall & Layanan `RB750Gr3` (Baseline 05 Des 2026)

- **Resource:** CPU `26%`, RAM free `174,6 / 256 MiB`, koneksi aktif `~4.330`, PPPoE aktif `18` sesi (`GGC-01..08`, `ujian1..8`, `PW-01`, `HUAWEI-01`), `one-session-per-host=no`.
- **Mangle & Raw:** Kosong (`0` rule).
- **Firewall Filter (`17` rule — jangan acuan nomor index saat `set`, selalu gunakan `[find ...]`):**
  - **Proteksi Inti `input` (AKTIF):**
    - `1.` Accept `established,related`
    - `2.` Accept `src-address-list=ADMIN_TRUSTED`
    - `2b.` Accept Login Hotspot `172.16.20.1` TCP `80,64872-64875` dari `br-hotspot-vlan20`
    - `3.` Drop manajemen TCP `21,22,23,80,443,8291,8728,8729` dari selain admin
  - **Proteksi Inti `forward` & CBT (AKTIF):**
    - `4.` Accept `established,related`
    - `5.` Accept `src-address-list=ADMIN_TRUSTED`
    - `6.` Drop akses ke `CORE_INFRA` (`192.168.1.0/24`, `10.10.10.1-10.10.10.9`)
    - `7.` Drop `ether3-PONDOK` → `PRIVATE_SMK_PROTECTED`
    - `7b.` Accept TCP `10.10.10.10:80` (ZyaCBT)
    - `7b2.` Reject `tcp-reset` TCP `10.10.10.10:443` (fallback HTTPS→HTTP Chrome/Chromebook)
    - `7c.` Drop selain port 80 ke `10.10.10.10`
    - `8.` Drop `br-hotspot-vlan20` → `PRIVATE_SMK_PROTECTED`
    - `9.` Drop `br-hotspot-vlan20` → `192.168.2.0/24` (Pondok)
  - **Blok Kontrol Ujian `forward`:**
    - `10a.` Fast-Reject DoT TCP `853` (`UJIAN_PPPOE_KELAS` → `ether1-WAN`): **AKTIF**
    - `10.` Blokir Internet Hotspot VLAN 20 (`br-hotspot-vlan20` → `ether1-WAN`, `drop`): **TOGGLE UJIAN/HARIAN**
    - `11.` Blokir Internet PPPoE Kelas (`UJIAN_PPPOE_KELAS` → `ether1-WAN`, `drop`): **TOGGLE UJIAN/HARIAN**
    - *(Rule `10b` QUIC UDP 443 & `10c` HTTPS TCP 443 `tcp-reset` sudah **DIHAPUS PERMANEN** pada 05 Des 2026 — jangan dibuat lagi karena memicu retry storm CPU 98%.)*
- **NAT (`8` rule aktif):**
  - `srcnat` masquerade: Lab (`192.168.50.0/24`), Remote ONT dari Server (`10.10.11.0/24 → 10.10.10.0/23`), Remote ONT dari Port Darurat (`10.10.99.0/24 → 10.10.10.0/23`), dan Internet `out-interface=ether1-WAN`.
  - `dstnat` Force DNS `53` (UDP & TCP): untuk `br-hotspot-vlan20` dan `[UJIAN] Force DNS PPPoE Kelas` (`src-address-list=UJIAN_PPPOE_KELAS`).
- **Address-List Inti:**
  - `ADMIN_TRUSTED`: `10.10.11.74`, `10.10.11.59`, `10.10.11.1-10.10.11.20`, `10.10.99.0/24`, `10.10.10.10`
  - `CORE_INFRA`: `192.168.1.0/24`, `10.10.10.1-10.10.10.9`
  - `PRIVATE_SMK_PROTECTED`: `10.10.10.0/23`, `192.168.1.0/24`, `192.168.50.0/24`
  - `UJIAN_PPPOE_KELAS`: `10.10.10.11-10.10.10.100` (`ujian1..9` `.41–.49`) + `10.10.10.109` (`PW-01`). IP `GGC-01..08` (`.101–.108` untuk manajemen & Wi-Fi `Pengawas`) **bersih di luar daftar blokir**.
- **Hotspot & DNS Static:**
  - `hs-smknuda` (`br-hotspot-vlan20`): **DISABLED** selama masa ujian.
  - DNS Static `[UJIAN-PROBE]` → `10.10.10.10` (`ttl=1m`): `18` domain aktif, `1` sengaja disabled (`www.gstatic.com`).

---

## 2. Batas Operasi `netctl.py` vs CLI MikroTik Langsung (WAJIB DIPAHAMI MUS)

> **PERINGATAN SINKRONISASI `netctl.py`:**
> 1. File `/home/smknuda2/mikrotik-smk/tools/netctl.py` di `smknuda2` masih versi **26 Nov 2026** (belum memuat fungsi toggle firewall/DNS Probe MikroTik).
> 2. Bahkan versi terbaru di `nomena` (2 Des 2026) masih menargetkan arsitektur lama (**Bridge VLAN 20**), sehingga menjalankan `netctl.py mode ujian/harian` akan mematikan DHCP lokal ONT dan Wi-Fi `Pengawas` (`WLAN1`) pada armada **Dual-WAN PPPoE (03 Des 2026)**.

### Matriks Keputusan Eksekusi untuk Mus

| Kebutuhan Operasi MikroTik | Jalur yang Dipakai | Status & Catatan |
|---|---|---|
| Cek/ubah bandwidth `4_PONDOK` | **`python3 tools/netctl.py pondok ...`** | **AMAN 100%** (dry-run default, `--apply` + verifikasi otomatis) |
| Ambil snapshot / laporan Blackbox / syslog | **`python3 tools/netctl.py telemetry ...`** | **AMAN 100%** (read-only / idempoten ke `data/telemetry.db`) |
| Audit live PPPoE active & secret | **`python3 tools/netctl.py drift`** | **AMAN (Read-Only)** — abaikan drift SSID saat sedang Mode Ujian Dual-WAN PPPoE |
| Kunci / buka internet kelas saat ujian | **SSH CLI MikroTik langsung** (Bagian 3B/3C) | **JANGAN pakai `netctl.py mode`!** |
| Kelola firewall filter, NAT, DNS Probe, address-list, Hotspot `hs-smknuda`, PPPoE server | **SSH CLI MikroTik langsung** | Selalu gunakan selector `[find ...]` (bukan nomor baris) |
| `netctl.py sync all --apply` | **HANYA saat Mode Harian** | **DILARANG saat Mode Ujian Dual-WAN PPPoE** (akan menimpa setelan ujian) |

---

## 3. Buku Komando Operasi MikroTik untuk Mus

### A. Operasi via `netctl.py` (di `/home/smknuda2/mikrotik-smk`)

```bash
cd /home/smknuda2/mikrotik-smk

# 1. Kontrol Bandwidth Pondok (Queue 4_PONDOK di RB750Gr3)
#    Ingat: urutan RouterOS selalu UPLOAD/DOWNLOAD!
python3 tools/netctl.py pondok status
python3 tools/netctl.py pondok kbm                    # Dry-run: 30M/30M + Burst 45M (06:30-12:30)
python3 tools/netctl.py pondok kbm --apply            # Terapkan KBM
python3 tools/netctl.py pondok normal --apply         # Terapkan Normal: 90M/95M (12:30-06:30)
python3 tools/netctl.py pondok custom --max-limit 50M/50M --limit-at 20M/20M --apply

# 2. Telemetri & Blackbox SQLite (RB750Gr3 + OLT)
python3 tools/netctl.py telemetry snapshot            # CPU, RAM, Hotspot, PPPoE, DHCP, DroppedPkts
python3 tools/netctl.py telemetry report --hours 24   # Laporan anomali & eksperimen 24 jam
python3 tools/netctl.py telemetry setup-syslog        # Cek status remote syslog UDP 5140
python3 tools/netctl.py telemetry prune --days 14     # Bersihkan log > 14 hari

# 3. Audit Read-Only PPPoE + OLT + Armada GGC
python3 tools/netctl.py drift
```

### B. Audit Cepat Firewall & Status Ujian (SSH Langsung — Read-Only)

```bash
ssh muse@10.10.10.1 '
:put "=== RESOURCE ==="; /system resource print;
:put "=== FW UJIAN ==="; /ip firewall filter print terse without-paging where comment~"UJIAN";
:put "=== HOTSPOT ==="; /ip hotspot print terse without-paging where name="hs-smknuda";
:put "=== DNS PROBE DISABLED/ACTIVE ==="; /ip dns static print terse without-paging where comment~"UJIAN-PROBE";
:put "=== PPP ACTIVE ==="; /ppp active print count-only;
:put "=== CONN ==="; /ip firewall connection print count-only
'
```

### C. Kunci Internet Siswa (Mulai Sesi Ujian — Dual-WAN PPPoE)

Mengaktifkan blokir internet untuk VLAN 20 (`10.`) & PPPoE Kelas (`11.`), memastikan DoT `10a` ON, memastikan Hotspot OFF, serta **memutus koneksi internet lama yang masih nempel** di `UJIAN_PPPOE_KELAS`:

```bash
ssh muse@10.10.10.1 '
/ip hotspot set [find name="hs-smknuda"] disabled=yes;
/ip firewall filter set [find comment~"10a\\."] disabled=no;
/ip firewall filter set [find chain=forward in-interface=br-hotspot-vlan20 out-interface=ether1-WAN action=drop] disabled=no;
/ip firewall filter set [find chain=forward src-address-list=UJIAN_PPPOE_KELAS out-interface=ether1-WAN action=drop] disabled=no;
{ :foreach c in=[/ip firewall connection find where src-address~"^10\\.10\\.10\\.(4[1-9]|109)\$" dst-address!="10.10.10.10" dst-address!="10.10.10.1"] do={ :do { /ip firewall connection remove $c } on-error={} } };
/ip dns cache flush
'
```

**Verifikasi wajib setelah mengunci (RouterOS v7.25 memisahkan field `src-address` & `src-port`, JANGAN pakai titik dua `:`!):**
```bash
ssh muse@10.10.10.1 '
/ip firewall filter print terse without-paging where comment~"UJIAN";
:put "=== CEK BOCOR (harus 0) ===";
/ip firewall connection print count-only where src-address~"^10\\.10\\.10\\.(4[1-9]|109)\$" dst-address!="10.10.10.10" dst-address!="10.10.10.1" assured=yes
'
```

### D. Buka Internet Siswa Sementara (Jeda / Selesai Sesi Harian, Dual-WAN Tetap Terpasang)

```bash
ssh muse@10.10.10.1 '
/ip firewall filter set [find chain=forward in-interface=br-hotspot-vlan20 out-interface=ether1-WAN action=drop] disabled=yes;
/ip firewall filter set [find chain=forward src-address-list=UJIAN_PPPOE_KELAS out-interface=ether1-WAN action=drop] disabled=yes;
/ip firewall filter print terse without-paging where comment~"UJIAN"
'
```

*(Catatan: Jika Beng juga meminta HP siswa tidak di-intercept DNS Probe saat istirahat, tambahkan `/ip dns static set [find comment~"UJIAN-PROBE"] disabled=yes; /ip dns cache flush` dan aktifkan kembali kecuali `www.gstatic.com` saat ujian dimulai lagi.)*

### E. Rollback Penuh MikroTik ke Mode Harian (HANYA Setelah Seluruh Ujian Selesai & Diperintahkan Beng)

Dijalankan **setelah** armada `GGC-01..08` dikembalikan ke Bridge VLAN 20 dan `PW-01` dikembalikan ke Mode Harian:

```bash
ssh muse@10.10.10.1 '
/ip firewall filter set [find comment~"10a\\."] disabled=yes;
/ip firewall filter set [find chain=forward in-interface=br-hotspot-vlan20 out-interface=ether1-WAN action=drop] disabled=yes;
/ip firewall filter set [find chain=forward src-address-list=UJIAN_PPPOE_KELAS out-interface=ether1-WAN action=drop] disabled=yes;
/ip dns static set [find comment~"UJIAN-PROBE"] disabled=yes;
/ip dns cache flush;
/ip hotspot set [find name="hs-smknuda"] disabled=no;
/interface pppoe-server server set [find service-name="service_pppoesmknuda"] one-session-per-host=yes
'
```

---

## 4. Aturan Pantangan Keras Operasi MikroTik (WAJIB DIPATUHI)

1. **DILARANG membuat atau memasang lagi rule `action=reject` untuk QUIC UDP 443 (`10b`) maupun HTTPS TCP 443 `reject-with=tcp-reset` (`10c`)** pada traffic outbound massal siswa (keduanya sudah dihapus permanen pada 05 Des 2026). Insiden 03 Des 2026 membuktikan `10c` memicu *retry storm* (~2,28 juta paket/4 menit) yang melonjakkan CPU `RB750Gr3` ke **98%**. Blokir massal WAJIB `action=drop` (`10.` & `11.`), `tcp-reset` hanya boleh untuk `7b2` (`10.10.10.10:443`) dan `10a` (DoT port `853`).
2. **DILARANG mengubah rule dengan nomor index (`set 17`, `remove 18`)** karena index bergeser setiap ada penambahan/penghapusan rule. Selalu pakai `[find ...]` yang spesifik.
3. **DILARANG men-disable/menghapus user `SERVER`, `admin`, atau `muse`**, maupun menghapus `/user ssh-keys` di `RB750Gr3` (`10.10.10.1`) dan `CRS309` (`10.10.10.2`).
4. **DILARANG mempersempit/menghapus `ADMIN_TRUSTED` & `ether5-CADANGAN`** (`10.10.11.74`, `10.10.11.59`, `10.10.11.1-20`, `10.10.10.10`, `10.10.99.0/24`) serta `Rule 1.`–`Rule 7c.` (proteksi akses admin & jalur CBT `10.10.10.10:80`).
5. **DILARANG salah urutan bandwidth Queue:** di RouterOS selalu **`UPLOAD/DOWNLOAD`** (contoh: `30M/30M`, `80M/150M`, `90M/95M`).
6. **JANGAN menyentuh `siakanuda2` (`10.10.11.59`)** dalam konteks operasi jaringan/`netctl` kecuali ada perintah eksplisit terpisah dari Beng.
7. **Verifikasi Baca-Ulang Wajib:** Setelah setiap perubahan firewall/queue/hotspot/DNS, selalu jalankan `print terse` / `count-only` untuk memastikan status aktual sebelum melapor ke Beng. Jangan pernah mengklaim status tanpa output verifikasi live.
