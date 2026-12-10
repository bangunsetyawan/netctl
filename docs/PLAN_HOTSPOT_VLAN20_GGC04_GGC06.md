# BLUEPRINT & RENCANA EKSEKUSI: Pilot Hotspot VLAN 20 (`GGC-04` & `GGC-06`)

**Tanggal Penyusunan:** 22 November 2026  
**Status Dokumen:** Blueprint Matang (Belum Dieksekusi — Menunggu Eksekutor)  
**Target Pilot:** `GGC-06` (`10.10.10.106` — Ruang 6) dan `GGC-04` (`10.10.10.104` — Ruang 4)  
**Nama SSID Hotspot Pilot (`SSID2` Paralel):**
- **2.4 GHz:** `smknuda@net` (`Open`, `VAP Isolation ON`, `MaxUserNum = 20`)
- **5 GHz:** `smknuda@net_5G` (`Open`, `VAP Isolation ON`, `MaxUserNum = 32`)  
**DNS Custom Portal:** `login.wifi` (akses manual: `http://login.wifi`, `login.wifi/`, atau fallback `http://172.16.20.1`)  
**Subnet & VLAN Hotspot:** `VLAN 20` (`vlan20-hotspot` di atas `ether2-PPPOE` **tanpa Bridge**) — `172.16.20.1/22` (`1.022 IP` anti MAC Acak)

---

## Ringkasan Keputusan Final

Rancangan ini menggunakan skema **Hybrid Paralel (Zero Downtime)**:
1. **Jalur Lama (`VLAN 1` untagged) tetap utuh 100%:** Server (`siakanuda2`, `smknuda2` / Tailscale), Core (`10.10.10.1–.10`), Kantor SMK, Kepsek, Lab Komputer, semua PPPoE aktif, akses remote GGC-Link `:8080`, dan **`SSID1` (`RUANG_4` & `RUANG_6`) tidak tersentuh sedikit pun**.
2. **Jalur Hotspot (`VLAN 20` tagged) ditumpangkan paralel:** Hanya mengaktifkan `WAN2` (`BRIDGE VLAN 20`) dan mengikatnya ke **`SSID2` (`smknuda@net` & `smknuda@net_5G`)** pada `GGC-06` dan `GGC-04`.
3. **Kenapa `smknuda@net` & `smknuda@net_5G` dipisah?** GGC-Link tidak memiliki fitur *Band Steering* (auto-redirect 2.4G → 5G). Dengan memisahkannya, HP lama (2.4G-only) hanya melihat `smknuda@net` dan tidak bingung, sedangkan HP dual-band modern secara alami memilih `smknuda@net_5G` yang jauh lebih cepat, minim interferensi, dan mudah lepas/pindah router saat keluar kelas.
4. **Target Eksekusi:** `GGC-06` (Blok Timur, Ch 11 / 157) dan `GGC-04` (Blok Selatan, Ch 6 / 149) dikerjakan berurutan untuk menguji kestabilan portal, isolasi firewall, MAC Acak, dan perpindahan lintas blok gedung (1× klik *"Masuk"* tetap nyambung tanpa login ulang).

---

## 1. Audit Hardware Live & Guardrails Anti-Lockout

### 1.1 Kapasitas Perangkat (Terverifikasi Live 22 Nov 2026)

| Perangkat | IP | Kondisi & Resource Live | Peran pada Blueprint `VLAN 20` | Catatan Batas Aman |
| :--- | :--- | :--- | :--- | :--- |
| **MikroTik RB750Gr3** (`750Gr3-Server`) | `10.10.10.1` | MIPS 4-thread @ 880 MHz (`CPU 9%`), RAM `185.2 / 256.0 MiB` free, **Flash `4.9 / 16.0 MiB` free**, RouterOS `7.25` (paket `routeros` saja), `898` koneksi, `6` PPP aktif | Gateway `172.16.20.1/22`, DHCP Server `/22`, Hotspot Server (`login.wifi`), Firewall isolasi, 1 Queue induk `fq-codel` | **DILARANG** simpan database/User Manager atau aset besar di flash (`4.9 MiB` free). **DILARANG** bikin dynamic queue per-HP |
| **MikroTik CRS309-1G-8S+** | `10.10.10.2` | ARM 2-core @ 800 MHz (`CPU 1%`), RAM `442.7 / 512.0 MiB` free, `v7.18.2`, `bridge_pppoe` (`HW-OFFLOAD=yes`, `vlan-filtering=no`) | Meneruskan frame `VLAN 1` & `VLAN 20` secara transparan di level switch chip | **TIDAK PERLU DIUBAH** |
| **TP-Link TL-SG3210** | `10.10.10.3` | L2 Managed Gigabit, semua port `Gi1/0/1–10` saat ini `General`, `PVID 1`, `Acceptable frame: All` | Tambah `VLAN 20 Tagged` hanya pada `Gi1/0/1` (CRS309) dan `Gi1/0/2` (OLT `GE1`) | **Jangan sentuh `PVID 1`** atau port `Gi1/0/3–10` (`smknuda2`/`siakanuda2` tetap terisolasi dari `VLAN 20`) |
| **OLT HIOSO HA7302CST** | `10.10.10.4` | FW `v7.85`, `CPU 2%`, `RAM 50.73%`, `oltPortVlan`=`0` (transparent), `oltOnu2Onu`=`Disable` | Meneruskan tag `802.1Q` (`0x8100`) transparan dan mengisolasi trafik antar-ONU | **TIDAK PERLU DIUBAH** |
| **GGC-Link G680L-XPON** (`GGC-04` & `GGC-06`) | `.10.104` & `.10.106` | Dual-Core ARM/MIPS ~1 GHz + HW NAT, RAM 128–256 MB, 4× Gigabit, AC1200, `IF_INSTNUM=2` (`TR069` & `PPPoE`) | Mode Multi-WAN: `WAN1` PPPoE tetap (`RUANG_X` & `:8080`), tambah `WAN2` `BRIDGE` `VLAN 20` untuk `SSID2` | Kerjakan `GGC-06` dulu (`b6`/`b10` kosong), lalu `GGC-04` (lepas `b6`/`b10` dari `WAN1` lebih dulu) |
| **Server `smknuda2`** | `10.10.11.74` | Core i3, Load `0.10`, RAM `6.8 / 7.7 GiB` available, SSD `98 / 111 GiB` free (`8%` terpakai) | Sub-router Tailscale remote + kandidat host **FreeRADIUS** (opsional jangka panjang setelah port naik ke `1G` di `Gi1/0/3`) | **Jangan dipakai dulu pada tahap pilot**, fokus Hotspot internal RB750Gr3 |

### 1.2 Aturan Anti-Lockout Mutlak (DILARANG DILANGGAR EKSEKUTOR)
1. **DILARANG memasukkan `ether2-PPPOE` ke dalam Bridge baru** di RB750Gr3! Buat interface `vlan` langsung di atas `ether2-PPPOE` (`0 ms` putus remote Tailscale).
2. **DILARANG menyentuh komponen lifeline berikut:**
   - `ether1-WAN`, IP `10.10.10.1/23`, `proxy-arp`, `dhcp_LAN-Server`, default route `192.168.1.1`, NAT `#0` & `#1`, `ADMIN_TRUSTED`, SSH `22`, WinBox `8291`.
   - `CRS309` (`10.10.10.2`), `OLT HIOSO` (`10.10.10.4`), dan port TP-Link `Gi1/0/3` s/d `Gi1/0/8` (termasuk `siakanuda2` `.11.59` & `smknuda2` `.11.74`).
   - `WAN1` (`2_INTERNET_R_VID_` PPPoE), `LAN1` (`bitBind1`), dan `SSID1` (`RUANG_4` / `RUANG_6`) pada `GGC-04` dan `GGC-06`.
   - **7-Rule Firewall dasar yang sudah berjalan:** Tidak boleh menghapus rule lama — hanya menambahkan **2 rule pelengkap** secara presisi.
3. **Urutan pengerjaan WAJIB:** Backup Total → RB750Gr3 → TP-Link → `GGC-06` (verifikasi penuh) → baru `GGC-04`.

---

## 2. Diagram Arsitektur 5 Hop (Paralel `VLAN 1` + `VLAN 20`)

```mermaid
flowchart TD
    RB["RB750Gr3 (10.10.10.1)"] -->|"VLAN 1 Untagged: 10.10.10.1/23 & PPPoE"| CRS["CRS309 (10.10.10.2) — Tidak Diubah"]
    RB -->|"VLAN 20 Tagged: vlan20-hotspot 172.16.20.1/22"| CRS
    CRS -->|"Gi1/0/1 General PVID 1 + VLAN 20 Tagged"| TP["TP-Link TL-SG3210 (10.10.10.3)"]
    TP -->|"Gi1/0/5-6 VLAN 1 Saja"| SRV["Server siakanuda2 & smknuda2 (Terisolasi dari VLAN 20)"]
    TP -->|"Gi1/0/2 General PVID 1 + VLAN 20 Tagged"| OLT["OLT HIOSO (10.10.10.4) — Transparent & ONU2ONU Disable"]
    OLT -->|"PON 0/1/2:1"| G6["GGC-06 (10.10.10.106) Ch 11/157"]
    OLT -->|"PON 0/1/2:5"| G4["GGC-04 (10.10.10.104) Ch 6/149"]
    G6 -->|"WAN1 PPPoE"| G6S1["LAN1 + SSID1: RUANG_6 + Remote :8080 (Utuh)"]
    G6 -->|"WAN2 Bridge VLAN 20"| G6S2["SSID2: smknuda@net & smknuda@net_5G (Hotspot)"]
    G4 -->|"WAN1 PPPoE"| G4S1["LAN1 + SSID1: RUANG_4 + Remote :8080 (Utuh)"]
    G4 -->|"WAN2 Bridge VLAN 20"| G4S2["SSID2: smknuda@net & smknuda@net_5G (Hotspot)"]
```

### Peta Aliran Ringkas
- **Jalur `VLAN 1` (Manajemen & Produksi Tetap):** `RB750Gr3 ether2-PPPOE` → `CRS309` → `TP-Link PVID 1` → `smknuda2`/`siakanuda2` & `OLT` → `WAN1` GGC-Link (`:8080` + `RUANG_4` / `RUANG_6`).
- **Jalur `VLAN 20` (Hotspot Harian Baru):** `RB750Gr3 vlan20-hotspot` → `CRS309` → `TP-Link Gi1/0/1–2 Tagged 20` → `OLT` → `WAN2 Bridge VLAN 20` → `SSID2` (`smknuda@net` & `smknuda@net_5G`).

---

## 3. Perbandingan Peran (`PPPoE` vs `Hotspot VLAN 20`) & Router Sekunder

| Mode Operasional | Jalur & Mekanisme | Skor Kecocokan | Dipakai Untuk Apa? |
| :--- | :--- | :---: | :--- |
| **Hotspot `VLAN 20`** (`smknuda@net` & `smknuda@net_5G`) | `WAN2 Bridge VLAN 20`, 1 Gateway RB750Gr3 (`/22`), 1 Queue `fq-codel`, 1 tombol *"Masuk"* | **82% (Terbaik Harian)** | Operasional Harian Sekolah (bebas bagi password, 1× klik untuk semua gedung, bebas drama MAC Acak kehabisan IP) |
| **PPPoE + WPA2-PSK** (`RUANG_X` / `KANTOR-SMK`) | `WAN1 PPPoE` untagged, NAT terisolasi di tiap GGC-Link | **95% (Terbaik Ujian)** | **Musim Ujian** (0% risiko pop-up macet/timeout), Kantor SMK, Ruang Kepsek, Lab PC |

### Rencana Pemanfaatan Router Sekunder (Setelah Pilot Sukses & Perluasan Penuh)
Semua router lama cukup di-set **Mode AP (`DHCP Server OFF`)** dan di-bind ke `VLAN 20` (lewat port `LAN2–4` GGC-Link terdekat atau access port `PVID 20` TP-Link):
- **`Archer C54`** (`15–25 HP`): Ruangan kecil–menengah (Perpustakaan / OSIS / Bengkel / Ruang Tamu), SSID `smknuda@net` & `smknuda@net_5G`.
- **`Tenda AC6`** (`12–18 HP`): Area HP Lab Komputer / Mushola / Piket (PC Lab tetap kabel `Ether4`).
- **`TL-WR840N`** (`8–12 HP`, 2.4G only): *Dead spot* bertrafik kecil (Pos Satpam / Kantin / UKS), SSID `smknuda@net`.
- **`CPE220`** (`20–25 HP`, sektoral 65°): Hadapkan ke area terbuka / halaman / lapangan (jauh dari channel kelas dalam), SSID `smknuda@net`.

---

## 4. Rancangan Logika User Hotspot (3 Level Bertahap)

Agar fleksibel tanpa membebani `RB750Gr3` sejak hari pertama, logika user disusun bertahap:

### Level 1 — Mode *"1 Tombol Masuk"* / Trial *(Wajib untuk Pilot Sekarang, Tanpa RADIUS)*
- **Alur User:** HP konek ke `smknuda@net` atau `smknuda@net_5G` → muncul halaman `login.wifi` → cukup klik 1 tombol **`MASUK INTERNET`** → langsung online (`username` otomatis tercetak sebagai `T-<MAC>`).
- **Kebijakan Sesi:**
  - `trial-uptime-limit = 4h` (cukup 1 sesi pagi sampai siang tanpa putus di tengah jam pelajaran).
  - `trial-uptime-reset = 1m` (jika 4 jam habis, dalam 1 menit bisa langsung klik *Masuk* lagi).
  - `idle-timeout = 20m` & `keepalive-timeout = 2m` (HP yang dibawa pulang atau keluar area otomatis dibersihkan dari tabel aktif).
  - `http-cookie-lifetime = 6h` (selama MAC acak sama di `smknuda@net` / `smknuda@net_5G`, pindah Ruang 4 ↔ Ruang 6 **tidak perlu klik Masuk ulang**).
- **Perangkat Non-Browser (Smart TV, Printer Wi-Fi, HP Beng):** Cukup didaftarkan di `/ip hotspot ip-binding type=bypassed` agar langsung tembus tanpa pop-up.
- **Beban RB750Gr3:** 0 akun manual, 0 dynamic queue, sangat ringan.

### Level 2 — Pisah Profil Siswa vs Guru di RB750Gr3 *(Opsional Harian, Masih Tanpa RADIUS)*
- Jika suatu saat perlu membedakan guru dan siswa tanpa pasang server tambahan:
  - **Siswa:** Tetap pakai tombol **`MASUK INTERNET`** (Trial 4 jam).
  - **Guru / Staf:** Klik link kecil *"Login Guru & Staf"* pada halaman yang sama → masukkan `10–30` akun lokal di `/ip hotspot user` (mis. `profile=GURU`, bebas reset 4 jam).
- **Beban RB750Gr3:** Cuma 10–30 baris di user list (< 10 KB), nol beban flash.

### Level 3 — Autentikasi Terpusat FreeRADIUS di `smknuda2` *(Jangka Panjang)*
- Baru diaktifkan **nanti** setelah kabel `smknuda2` naik ke port `1G` TP-Link (`Gi1/0/3`) dan jika sekolah butuh:
  - Login memakai **NIS siswa / NIP guru** (sinkron dengan data SIAKANUDA).
  - Pencatatan riwayat login/pemakaian (*accounting*) permanen di SSD `98 GiB` `smknuda2` (RB750Gr3 hanya bertindak sebagai *RADIUS client* `use-radius=yes`).

---

## 5. Rancangan Dasar Halaman Login Ringan (`hotspot-smknuda`, Total < 5 KB)

**Syarat Desain Teknis:**
- **HTTP Murni (`login-by=trial,cookie,http-chap` tanpa `https`):** Menghindari layar merah *Certificate Invalid* di Android/iOS.
- **Zero External Asset:** Tidak memakai gambar besar, Bootstrap, Google Fonts, atau CDN luar (halaman terbuka instan `< 0,5 detik` dan aman untuk free flash RB750Gr3 yang tersisa `4.9 MiB`).
- **4 File Minimal** di folder `hotspot-smknuda` (atau `flash/hotspot-smknuda` — cek hasil `/file print` pada Tahap 3A):

#### 1) `login.html` (~2.1 KB)
```html
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="pragma" content="no-cache">
<meta http-equiv="expires" content="-1">
<title>Wi-Fi SMK NU Darussalam</title>
<style>
*{box-sizing:border-box;font-family:system-ui,-apple-system,sans-serif}
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#e2e8f0;padding:16px}
.card{width:100%;max-width:380px;background:#1e293b;border:1px solid #334155;border-radius:14px;padding:24px;text-align:center;box-shadow:0 12px 30px rgba(0,0,0,.35)}
.badge{display:inline-block;background:#065f46;color:#a7f3d0;font-size:12px;font-weight:700;padding:4px 10px;border-radius:99px;margin-bottom:10px}
h1{font-size:20px;margin:0 0 6px;color:#fff}
p{font-size:13px;color:#94a3b8;margin:0 0 18px;line-height:1.5}
.err{background:#7f1d1d;color:#fecaca;font-size:12px;padding:10px;border-radius:8px;margin-bottom:14px}
.btn{display:block;width:100%;padding:14px;background:#10b981;color:#052e16;font-weight:800;font-size:16px;text-decoration:none;border-radius:10px;border:0;cursor:pointer}
.btn:active{background:#059669}
.meta{margin-top:16px;padding-top:12px;border-top:1px solid #334155;font-size:11px;color:#64748b;line-height:1.6}
.meta b{color:#cbd5e1}
</style>
</head>
<body>
<div class="card">
  <div class="badge">HOTSPOT SEKOLAH</div>
  <h1>SMK NU Darussalam</h1>
  <p>Silakan tekan tombol di bawah untuk mulai terhubung ke jaringan internet sekolah.</p>
  $(if error)<div class="err">$(error)</div>$(endif)
  $(if trial == 'yes')
    <a class="btn" href="$(link-login-only)?dst=$(link-orig-esc)&amp;username=T-$(mac-esc)">MASUK INTERNET</a>
  $(else)
    <div class="err">Sesi sementara penuh/menunggu reset 1 menit. Silakan muat ulang sebentar lagi.</div>
  $(endif)
  <!-- OPSIONAL LEVEL 2 (aktifkan nanti jika butuh login Guru/Staf):
  <form name="login" action="$(link-login-only)" method="post" style="margin-top:14px">
    <input type="hidden" name="dst" value="$(link-orig)">
    <input type="text" name="username" placeholder="Username Guru">
    <input type="password" name="password" placeholder="Password">
    <button type="submit">Login Akun</button>
  </form>
  -->
  <div class="meta">
    Alamat manual: <b>http://login.wifi</b><br>
    IP: <b>$(ip)</b> &bull; MAC: <b>$(mac)</b>
  </div>
</div>
</body>
</html>
```

#### 2) `alogin.html` (~0.7 KB)
```html
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="2; url=$(link-redirect)">
<title>Terhubung — SMK NU Darussalam</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;text-align:center;padding:16px}
.box{background:#1e293b;border:1px solid #10b981;border-radius:14px;padding:24px;max-width:340px}
a{color:#34d399;font-weight:700}
</style>
</head>
<body>
<div class="box">
  <h2>Berhasil Terhubung</h2>
  <p>Mengalihkan ke halaman tujuan... Jika tidak terbuka otomatis, <a href="$(link-redirect)">klik di sini</a>.</p>
</div>
</body>
</html>
```

#### 3) `status.html` (~1.2 KB)
```html
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
$(if refresh-timeout)<meta http-equiv="refresh" content="$(refresh-timeout-secs)">$(endif)
<title>Status Wi-Fi SMK NU Darussalam</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;padding:16px}
.card{width:100%;max-width:360px;background:#1e293b;border:1px solid #334155;border-radius:14px;padding:22px}
h2{margin:0 0 12px;font-size:18px;text-align:center}
table{width:100%;font-size:13px;border-collapse:collapse;margin-bottom:16px}
td{padding:6px 0;border-bottom:1px solid #334155}
td:last-child{text-align:right;font-weight:700;color:#fff}
.out{width:100%;padding:11px;border:0;border-radius:8px;background:#ef4444;color:#fff;font-weight:700;cursor:pointer}
</style>
</head>
<body>
<div class="card">
  <h2>Status Koneksi Aktif</h2>
  <table>
    <tr><td>User</td><td>$(username)</td></tr>
    <tr><td>IP Anda</td><td>$(ip)</td></tr>
    <tr><td>MAC</td><td>$(mac)</td></tr>
    <tr><td>Upload / Download</td><td>$(bytes-in-nice) / $(bytes-out-nice)</td></tr>
    <tr><td>Aktif / Sisa</td><td>$(uptime) / $(session-time-left)</td></tr>
  </table>
  <form action="$(link-logout)" method="post">
    <button class="out" type="submit">Keluar (Logout)</button>
  </form>
</div>
</body>
</html>
```

#### 4) `error.html` (~0.6 KB)
```html
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Error Hotspot — SMK NU Darussalam</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;padding:16px;text-align:center}
.box{background:#1e293b;border:1px solid #ef4444;border-radius:14px;padding:24px;max-width:340px}
a{display:inline-block;margin-top:12px;padding:10px 18px;background:#10b981;color:#052e16;font-weight:700;border-radius:8px;text-decoration:none}
</style>
</head>
<body>
<div class="box">
  <h3>Terjadi Kendala Koneksi</h3>
  <p>$(error)</p>
  <a href="$(link-login)">Kembali ke Halaman Masuk</a>
</div>
</body>
</html>
```

---

## 6. Urutan Eksekusi Presisi untuk Model Eksekutor (Tahap 0 – Tahap 6)

### Tahap 0 — Pre-Flight & Backup Total (WAJIB Sebelum Ubah Apa Pun)
1. **RB750Gr3:** Simpan snapshot pra-perubahan:
   ```bash
   ssh admin@10.10.10.1 '/export show-sensitive' > /home/nomena/projects/mikrotik-smk/export_22nov2026_step13_pre_hotspot_vlan20.rsc
   ```
2. **TP-Link:** Simpan `show running-config` via `python3 /home/nomena/projects/mikrotik-smk/tplink_cli.py "show running-config" > /home/nomena/projects/mikrotik-smk/tplink_pre_vlan20.txt`.
3. **GGC-06 & GGC-04:** Jalankan audit awal `python3 /home/nomena/projects/mikrotik-smk/ggc_tool.py 10.10.10.106` dan `10.10.10.104`, catat nilai PPPoE, channel, SSID1, dan binding awal.

---

### Tahap 1 — RB750Gr3: Sub-Interface `VLAN 20`, IP `/22`, & DHCP Server
Jalankan via SSH `admin@10.10.10.1`:
```routeros
/interface vlan add name=vlan20-hotspot vlan-id=20 interface=ether2-PPPOE comment="[ HOTSPOT HARIAN SMK - VLAN 20 ]"
/ip address add address=172.16.20.1/22 interface=vlan20-hotspot comment="Gateway Hotspot Harian SMK (/22 - 1022 IP anti MAC acak)"
/ip pool add name=pool_HOTSPOT ranges=172.16.20.10-172.16.23.254 comment="Pool Hotspot SMK VLAN 20"
/ip dhcp-server network add address=172.16.20.0/22 gateway=172.16.20.1 dns-server=172.16.20.1 comment="Network Hotspot VLAN 20 (DNS ke RB750Gr3)"
/ip dhcp-server add name=dhcp-hotspot interface=vlan20-hotspot address-pool=pool_HOTSPOT lease-time=1h disabled=no
```
**Verifikasi Tahap 1:**
- `/interface vlan print terse` menampilkan `vlan20-hotspot` status `R` (`running`).
- Ping ke `10.10.10.1` dan `10.10.11.74` tetap `0%` loss.

---

### Tahap 2 — RB750Gr3: Tambah Subnet ke `TOTAL_TRAFIC` & 1 Queue Induk `fq-codel`
Pastikan trafik Hotspot masuk ke antrean induk `TOTAL_TRAFIC` dengan **1 child queue** saja (tanpa queue per-user):
```routeros
/queue simple set [find name="TOTAL_TRAFIC"] target=10.10.10.0/23,192.168.2.0/24,192.168.50.0/24,172.16.20.0/22
/queue simple add name=5_HOTSPOT_SMK target=172.16.20.0/22 parent=TOTAL_TRAFIC queue=fq-codel-pppoe/fq-codel-pppoe priority=5/5 limit-at=20M/30M max-limit=80M/120M comment="Prioritas 5: Induk Hotspot Harian SMK (VLAN 20 - 1 Queue fq-codel)"
```
*(Catatan: Jangan sentuh `#0 0_BYPASS_LOKAL`, `1_SERVER_LAN`, `2_SMK_PPPOE`, `3_LAB_KOMPUTER`, maupun `4_PONDOK`.)*

---

### Tahap 3 — RB750Gr3: Upload HTML Login + Hotspot Server + Integrasi 7-Rule Firewall → 9 Rule
1. **Tahap 3A — Cek Root Storage & Upload 4 File HTML:**
   - Cek `/file print` di RB750Gr3 untuk melihat apakah direktori permanen menggunakan `flash/` atau root (saat ini `html-directory=hotspot` pada default profile).
   - Buat ke-4 file HTML di folder lokal `/home/nomena/projects/mikrotik-smk/hotspot-smknuda/` lalu upload dengan `scp` ke path yang sesuai (mis. `flash/hotspot-smknuda` jika `/file print` memakai `flash/`, atau `hotspot-smknuda` jika tidak).
   - Verifikasi `/system resource print`: `free-hdd-space` **HARUS tetap `> 4.5 MiB`** (tidak boleh turun di bawah `3.5 MiB`).

2. **Tahap 3B — Buat Hotspot Profile, Tuning User Profile, & Aktifkan Hotspot Server:**
   ```routeros
   /ip hotspot profile add name=hsprof-smknuda hotspot-address=172.16.20.1 dns-name=login.wifi html-directory=<PATH_HOTSPOT_SMKNUDA> install-hotspot-queue=no login-by=trial,cookie,http-chap trial-uptime-limit=4h trial-uptime-reset=1m http-cookie-lifetime=6h use-radius=no
   /ip hotspot user profile set [find name="default"] rate-limit="" shared-users=unlimited keepalive-timeout=2m idle-timeout=20m
   /ip hotspot add name=hs-smknuda interface=vlan20-hotspot address-pool=none profile=hsprof-smknuda idle-timeout=20m keepalive-timeout=2m disabled=no
   ```
   *(Ganti `<PATH_HOTSPOT_SMKNUDA>` sesuai hasil cek Tahap 3A. Pastikan `address-pool=none`, `install-hotspot-queue=no`, dan `rate-limit=""` benar-benar terset agar 0 dynamic queue tercipta.)*

3. **Tahap 3C — Tambah 2 Rule Pelengkap Firewall (Menjaga 7-Rule Awal Tetap Rapi):**
   - **Rule `2b` (INPUT — wajib diletakkan TEPAT DI ATAS Rule `#2` `Selain Admin DILARANG buka WinBox...`):**
     ```routeros
     /ip firewall filter add chain=input action=accept in-interface=vlan20-hotspot dst-address=172.16.20.1 protocol=tcp dst-port=80,64872-64875 place-before=[find comment~"Selain Admin DILARANG buka WinBox"] comment="2b. [INPUT] Izinkan halaman Login & Status Hotspot (hanya ke 172.16.20.1)"
     ```
     *Fungsi:* Tanpa rule ini, Rule `#2` akan memblokir port `80` saat klien `VLAN 20` membuka `http://login.wifi` (`172.16.20.1`). Dengan `dst-address=172.16.20.1` + `dst-port=80,64872-64875`, WinBox (`8291`), SSH (`22`), HTTPS (`443`), dan WebFig (`10.10.10.1:80`) **tetap 100% tertutup** bagi user Hotspot.
   - **Rule `8` (FORWARD — diletakkan paling bawah setelah Rule `#6` Pondok):**
     ```routeros
     /ip firewall filter add chain=forward action=drop in-interface=vlan20-hotspot dst-address-list=PRIVATE_SMK_PROTECTED comment="8. [FORWARD] Hotspot VLAN 20 DILARANG masuk ke Server, Core & Lab (hanya Internet)"
     ```
     *Fungsi:* Mengisolasi user `VLAN 20` agar tidak bisa mengakses `siakanuda2` (`10.10.11.59`), `smknuda2` (`10.10.11.74`), web `:8080` GGC-Link (`10.10.10.x`), Modem ZTE (`192.168.1.1`), dan Lab (`192.168.50.0/24`). Akses publik `smknuda.my.id` melalui Cloudflare/Internet tetap lancar via `ether1-WAN`.
   - **Verifikasi Firewall:** Cek `/ip firewall filter print` — pastikan urutan static rules rapi dari `1.` s/d `8.` dan tidak ada rule `ADMIN_TRUSTED` yang tertutup rule `drop`.

---

### Tahap 4 — TP-Link TL-SG3210 (`10.10.10.3`): Tambah `VLAN 20 Tagged` di `Gi1/0/1` & `Gi1/0/2`
> **Perhatian Penting untuk Eksekutor:** Script `tplink_cli.py` yang ada di workspace membuka koneksi Telnet baru untuk setiap 1 perintah dan langsung menutupnya, sehingga tidak bisa menyimpan state masuk ke mode `configure`. Eksekutor **WAJIB** menggunakan script Python kecil dalam **1 sesi Telnet tunggal** (mengikuti cara login `tplink_cli.py`: `beng` / `beng99123` → `enable`) untuk mengirim seluruh blok di bawah secara berurutan:

```text
configure
vlan 20
 name HOTSPOT_SMK
 exit
interface gigabitEthernet 1/0/1
 switchport general allowed vlan 20 tagged
 exit
interface gigabitEthernet 1/0/2
 switchport general allowed vlan 20 tagged
 exit
end
```

**Verifikasi Wajib SEBELUM `copy running-config startup-config`:**
1. `show vlan` → `VLAN 1` tetap berisi `Gi1/0/1` s/d `Gi1/0/10`; `VLAN 20` (`HOTSPOT_SMK`) aktif di `Gi1/0/1, Gi1/0/2` saja.
2. `show interface switchport` → `Gi1/0/1` & `Gi1/0/2` tetap `General`, **`PVID = 1`**, `Acceptable frame = All`.
3. Ping ke `10.10.10.1`, `10.10.10.104`, dan `10.10.10.106` semuanya `0%` packet loss.
4. Setelah ke-3 poin di atas terkonfirmasi OK, baru jalankan `copy running-config startup-config` di TP-Link.

---

### Tahap 5 — Konfigurasi `WAN2` + `SSID2` Paralel (`GGC-06` Dulu, Lalu `GGC-04`)

> **Catatan Teknis `ggc_tool.py`:** Script `ggc_tool.py` saat ini menargetkan `WLAN1`/`WLAN5` (`SSID1`) dan `IF_INDEX=1` (`WAN1`). Eksekutor **DILARANG** memakai `set_pppoe()` atau memodifikasi `IF_INDEX=1` kecuali untuk melepas centang `b6`/`b10` pada `GGC-04` jika memang terikat di sana. Gunakan helper Python baru (meminjam class `GGCClient` / token sesi `parse_tm` & `get_session_token` dari `ggc_tool.py`) untuk mengonfigurasi **`WLAN2` / `WLAN6` (`SSID2`)** dan **Create WAN `index=2` (`BRIDGE`, `VLAN 20`)**.

#### Langkah 5A — `GGC-06` (`10.10.10.106`, Ruang 6 — Dikerjakan Duluan)
1. Audit awal `net_ethwan_conf_t.gch` untuk memastikan `IF_INSTNUM=2` dan `WAN1` hanya memegang `b1` (LAN1), `b5` (SSID1 2.4G), `b9` (SSID1 5G).
2. **Aktifkan `SSID2` 2.4 GHz (`IGD.LD1.WLAN2` di `net_wlan_essid_t.gch` & `net_wlan_secrity_t.gch`):**
   - `Enable = 1`, `ESSID = smknuda@net`, `ESSIDHideEnable = 0`, `VapIsolationEnable = 1`, `MaxUserNum = 20`.
   - Security (`net_wlan_secrity_t.gch` untuk `IGD.LD1.WLAN2`): `BeaconType = None` (Open, karena gerbang masuk berada di Hotspot).
3. **Aktifkan `SSID2` 5 GHz (`IGD.LD1.WLAN6` di `net_wlan_essid_t2.gch` & `net_wlan_secrity_t2.gch`):**
   - `Enable = 1`, `ESSID = smknuda@net_5G`, `ESSIDHideEnable = 0`, `VapIsolationEnable = 1`, `MaxUserNum = 32`.
   - Security (`net_wlan_secrity_t2.gch` untuk `IGD.LD1.WLAN6`): `BeaconType = None` (Open).
4. **Buat `WAN2` (`Create WAN Connection` → `index=2`) di `net_ethwan_conf_t.gch`:**
   - Protocol: `IPv4`, Mode: **`BRIDGE`**.
   - VLAN: Mode Tag (`WBDMode` sesuai form JS halaman tersebut), **`VLANID = 20`**, `Priority = 0`.
   - Binding: Centang **HANYA `bitBind6` (`SSID2 2.4G`) dan `bitBind10` (`SSID2 5G`)**. Pastikan `bitBind1`, `bitBind5`, `bitBind9` tetap kosong di `WAN2`.
   - TX Power 2.4G biarkan di `80%` terlebih dahulu agar besok di lokasi bisa diuji perbandingannya (`80%` vs `40%` vs `20%`).
5. **Verifikasi Wajib `GGC-06` (HARUS LULUS sebelum menyentuh `GGC-04`!):**
   - `http://10.10.10.106:8080` tetap bisa dibuka & login normal.
   - `<pppoe-GGC-06>` di RB750Gr3 tetap aktif dan `WAN1` masih membawa `RUANG_6` / `RUANG_6_5G` + `LAN1`.
   - `WAN2` (`BRIDGE`, `VLANID=20`) tersimpan dengan `IF_ERRORSTR == SUCC` dan binding tepat pada `SSID2` 2.4G & 5G.

#### Langkah 5B — `GGC-04` (`10.10.10.104`, Ruang 4 — Dikerjakan Kedua)
1. **Pengecekan Wajib `bitBind` pada `WAN1` (`index=1`):**
   - Audit malam 22 Nov menunjukkan `Frm_bitBind_enable_6=1` & `Frm_bitBind_enable_10=1` pada `GGC-04`.
   - Sebelum membuat `WAN2`, eksekutor wajib membaca objek `WAN1` (`index=1`, `2_INTERNET_R_VID_`): jika `b6` (`SSID2 2.4G`) dan `b10` (`SSID2 5G`) ternyata masih tercentang di `WAN1`, lepas centang **`b6` dan `b10` saja** dari `WAN1` (JANGAN menyentuh `b1`, `b5`, `b9`, ataupun username/password PPPoE!).
2. Ulangi langkah 2, 3, dan 4 persis seperti pada `GGC-06`:
   - `SSID2` 2.4G (`IGD.LD1.WLAN2`): `smknuda@net`, Open, `VapIsolationEnable=1`, `MaxUserNum=20`.
   - `SSID2` 5G (`IGD.LD1.WLAN6`): `smknuda@net_5G`, Open, `VapIsolationEnable=1`, `MaxUserNum=32`.
   - `WAN2` (`index=2`): `BRIDGE` IPv4, `VLANID=20`, binding HANYA `bitBind6` & `bitBind10`.
3. Verifikasi `<pppoe-GGC-04>` tetap aktif, `10.10.10.104:8080` responsif, `RUANG_4` / `RUANG_4_5G` tetap hidup di `WAN1`, dan `WAN2` (`BRIDGE VLAN 20`) tersimpan bersih.

---

### Tahap 6 — Verifikasi Remote Menyeluruh & Backup Final
1. **Tes Preview Halaman Login dari PC `nomena`:**
   - Buka `http://172.16.20.1/login` (lewat browser atau `curl -I`) — harus mengembalikan HTML login `SMK NU Darussalam` beserta tombol `MASUK INTERNET`.
2. **Verifikasi 7 Target `ADMIN_TRUSTED` via Tailscale (`smknuda2`):**
   - `192.168.1.1:80` (Modem ZTE), `10.10.10.1:8291/22` (RB750Gr3), `10.10.10.2:22` (CRS309), `10.10.10.3:80/23` (TP-Link), `10.10.10.4:80` (OLT), `10.10.10.104:8080` & `10.10.10.106:8080` (`GGC-04/06`), dan `10.10.11.59:22` (`siakanuda2`) semuanya **HARUS OK**.
3. **Audit Kesehatan RB750Gr3:**
   - `/system resource print` (`cpu-load` normal, `free-hdd-space > 3.5 MiB`).
   - `/ip firewall filter print` & `/queue simple print` (`0` entry invalid/merah).
4. **Backup Final Pasca-Setup:**
   ```bash
   ssh admin@10.10.10.1 '/export show-sensitive' > /home/nomena/projects/mikrotik-smk/export_22nov2026_step14_hotspot_vlan20_pilot.rsc
   ```

---

## 7. Checklist Pengujian Lapangan Besok (Ruang 4 & Ruang 6)

Saat berada di sekolah dengan minimal 2 merek HP (misal HP 2.4G-only seperti Realme C2 + HP dual-band 5G), uji berurutan:

- [ ] **1. Tes DHCP & Jalur VLAN 20:**
  Konek ke `smknuda@net_5G` (HP 5G) dan `smknuda@net` (Realme C2) di Ruang 4. Pastikan HP mendapat IP **`172.16.20.x–23.x`** dengan Gateway `172.16.20.1` (**BUKAN `192.168.1.x`!** Jika mendapat `192.168.1.x`, berarti binding `SSID2` masih ke `WAN1` atau tag `VLAN 20` tersaring di jalur L2).
- [ ] **2. Tes Captive Portal & DNS Custom `login.wifi`:**
  Perhatikan apakah notifikasi pop-up portal otomatis muncul; jika tidak, buka browser dan ketik **`http://login.wifi`** (atau `login.wifi/`) → klik **`MASUK INTERNET`** → pastikan terhubung ke internet dan bisa membuka **`smknuda.my.id`** (via Cloudflare).
- [ ] **3. Tes Isolasi Firewall & `ADMIN_TRUSTED`:**
  - Dalam kondisi terhubung `smknuda@net` (**Tailscale OFF**), coba akses `192.168.1.1`, `10.10.10.1`, `10.10.10.2`, `10.10.10.3`, `10.10.10.4`, `10.10.10.104:8080`, `10.10.11.59` → **WAJIB GAGAL/TIMEOUT SEMUA**.
  - Nyalakan **Tailscale ON** di HP Beng → semua target admin di atas **WAJIB TEMBUS**.
- [ ] **4. Tes Roaming Lintas Blok (`GGC-04` Ruang 4 ↔ `GGC-06` Ruang 6):**
  Setelah klik Masuk di Ruang 4, matikan sebentar atau bawa HP berjalan dari Ruang 4 ke Ruang 6 dan konek ulang ke `smknuda@net` / `smknuda@net_5G`. Verifikasi di `/ip hotspot active print`:
  - HP **langsung online tanpa muncul halaman login ulang**.
  - `MAC Address` acak tetap sama (hanya 1 entri per HP karena nama SSID sama).
- [ ] **5. Analisis Spektrum & Radius TX Power Real-Time:**
  Ukur RSSI `smknuda@net` (2.4G) dan `smknuda@net_5G` (5G) sambil membandingkan **TX Power 2.4G `80%` vs `40%` vs `20%`**:
  - Target di sudut terjauh **di dalam kelas:** `-50` s/d `-65 dBm` (stabil penuh).
  - Target **di luar pintu / blok sebelah:** di bawah `-75` s/d `-82 dBm` (segera terlepas dari router lama).

---

## 8. Prosedur Rollback Instan (< 30 Detik) & Rambu Berhenti

### 8.1 Rollback Bersih Jika Hasil Uji Tidak Sesuai Harapan
Jalankan berurutan dari ujung endpoint ke core:
1. **`GGC-04` & `GGC-06`:** Hapus `WAN2` (`index=2`) dan nonaktifkan `SSID2` (`IGD.LD1.WLAN2` & `IGD.LD1.WLAN6`). `WAN1` & `RUANG_4/6` tetap hidup sepanjang proses.
2. **RB750Gr3:**
   ```routeros
   /ip hotspot remove [find name="hs-smknuda"]
   /ip hotspot profile remove [find name="hsprof-smknuda"]
   /ip dhcp-server remove [find name="dhcp-hotspot"]
   /ip dhcp-server network remove [find address="172.16.20.0/22"]
   /ip pool remove [find name="pool_HOTSPOT"]
   /ip address remove [find interface="vlan20-hotspot"]
   /ip firewall filter remove [find comment~"Hotspot"]
   /queue simple remove [find name="5_HOTSPOT_SMK"]
   /queue simple set [find name="TOTAL_TRAFIC"] target=10.10.10.0/23,192.168.2.0/24,192.168.50.0/24
   /interface vlan remove [find name="vlan20-hotspot"]
   ```
3. **TP-Link TL-SG3210:** Masuk 1 sesi Telnet → `configure` → `no vlan 20` → `copy running-config startup-config`.

### 8.2 Rambu Berhenti ("Re-Plan If") untuk Model Eksekutor
Model eksekutor **WAJIB berhenti dan melapor** (tidak boleh menebak atau memaksakan retry berulang) apabila terjadi salah satu kondisi berikut:
1. `free-hdd-space` RB750Gr3 menyusut di bawah `3.5 MiB` saat menyiapkan folder HTML Hotspot.
2. Perubahan TP-Link pada `Gi1/0/1–2` menyebabkan packet loss ke `10.10.10.1` atau menggeser `PVID` keluar dari `1`.
3. Pengisian form `net_ethwan_conf_t.gch` pada `GGC-06` gagal menyimpan `WAN2` (`BRIDGE VLAN 20`), menghasilkan `IF_ERRORSTR != SUCC`, atau memutus `<pppoe-GGC-06>` / akses `:8080` (**jangan lanjut ke `GGC-04`!**).
4. Salah satu dari 7 target `ADMIN_TRUSTED` gagal terakses setelah 2 rule firewall baru (`2b` & `8`) aktif.
5. Saat tes lapangan besok, HP yang konek ke `smknuda@net` mendapat IP `192.168.1.x` alih-alih `172.16.20.x–23.x`.
