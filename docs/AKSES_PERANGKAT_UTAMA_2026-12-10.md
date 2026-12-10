# Akses Perangkat Utama — 10 Desember 2026

Ringkasan perangkat utama jaringan SMK NU Darussalam dan perubahan yang dibuat malam 10 Desember 2026. Semua perangkat di bawah sudah bisa diakses dan terverifikasi.

## 1. Perangkat utama

| Perangkat | Alamat | Akses | Keterangan |
|---|---|---|---|
| RB750Gr3 (MikroTik utama) | 10.10.10.1 | WinBox + SSH | RouterOS 7.25. User: SERVER (Beng), admin (netctl), muse (Mus). |
| CRS309 | 10.10.10.2 | WinBox + SSH | Dari rumah bisa via Tailscale. User: admin, SERVER, muse (semua full). |
| OLT HIOSO | 10.10.10.4 | HTTP | Login `smknetctl`. 10/14 ONU online (cek 10 Des 20:37). |
| TP-Link TL-SG3210 | 10.10.10.3 | Telnet (23) | Login `smknetctl`. SW 3.0.4. |
| smknuda2 | 10.10.11.74 / 100.98.131.115 | SSH | Jump host + host netctl & ZyaCBT. |

Catatan: nilai password TIDAK ditulis di dokumen ini. Password OLT/switch tersimpan di Secure Vault ("OLT-LOGIN"). Password admin RB750Gr3 dan password user muse CRS309 hanya diketahui Beng.

## 2. Yang diubah malam ini (10 Des 2026)

### CRS309 — allow-list SSH & WinBox
- Penyebab: Beng tidak bisa login dari rumah. Trafik Tailscale dari rumah terlihat CRS309 sebagai `10.10.10.10` (masquerade smknuda2, setelah alias CBT jadi IP primer), dan alamat itu belum ada di daftar yang diizinkan — koneksi diputus sebelum muncul prompt login.
- Perbaikan (nomena, ~20:54): tambah `10.10.10.10/32` ke allow-list SSH (22) dan WinBox (8291).
- Daftar lengkap sekarang (sama untuk SSH dan WinBox): `10.10.11.74/32`, `10.10.11.59/32`, `10.10.11.0/27`, `10.10.10.1/32`, `10.10.99.0/24`, `10.10.10.10/32`. Tidak ada yang dihapus (terverifikasi Mus via `/ip service print`).
- Sesudahnya Beng berhasil WinBox dari rumah via Tailscale, dan nomena berhasil tes SSH langsung via Tailscale.

### CRS309 — user muse (akses SSH Mus)
- User `muse` dibuat Beng ~20:57 (grup full).
- Kunci SSH Mus (`ssh-ed25519`, pemilik `hatch`) dipasang Mus sendiri ~21:06 (upload via SFTP + import), lalu terverifikasi bisa SSH langsung dari VM Mus.
- User `muse` diberi password lagi oleh Beng (~21:07) supaya WinBox aman. SSH pakai kunci tetap jalan sesudahnya (terverifikasi).
- Catatan: login SSH pertama yang berhasil (20:57) ternyata memakai kunci smknuda2/admin, bukan kunci Mus — kunci Mus belum pernah diberikan/dipasang sampai 21:06.

### OLT HIOSO (10.10.10.4)
- Password login masih bawaan pabrik (ditemukan Beng 10 Des).
- Beng buat login baru `smknetctl` (~20:34, tersimpan di vault "OLT-LOGIN") dan menghapus user bawaan.
- `.env` di smknuda2 diupdate (`OLT_USER`/`OLT_PASS`) dan terverifikasi lewat drift — 10/14 ONU online, uptime 5j20m saat dicek.

### Switch TP-Link TL-SG3210 (10.10.10.3)
- Login lama (`beng`) dihapus Beng; login baru `smknetctl`, password sama seperti OLT.
- `.env` di smknuda2 diupdate (`TPLINK_USER`/`TPLINK_PASS`) dan terverifikasi langsung dengan `tools/tplink_cli.py` (Telnet) — SW 3.0.4 Build 20220624 Rel.60744, uptime 5j25m saat dicek.
- Catatan: `drift` tidak mengecek switch; satu-satunya cek switch adalah `tplink_cli.py`.

### RB750Gr3 — admin diberi password
- Beng memberi password pada user `admin` (~20:28).
- Telemetri netctl tetap jalan sesudahnya, karena login pakai kunci SSH, bukan password (terverifikasi lewat drift 20:29).

## 3. Kunci SSH di RB750Gr3 (4 kunci)

| User | Info | Fingerprint | Keterangan |
|---|---|---|---|
| admin | (tanpa label) | SHA256:cw4n8GIE... | Kunci nomena (komentar `bangunsetyawan@github`). Masih aktif dipakai — ada login SSH admin dari 10.10.10.10 (jalur Tailscale nomena) 10 Des jam 18:58, 18:59, 20:44, 20:45. **Jangan dihapus.** Bukan kunci Netctl. |
| admin | smknuda-winlab | SHA256:BqS2iAAU... | Kunci laptop Windows Beng. |
| admin | smknuda2@smknuda2 | SHA256:IHMAwijn... | Kunci Netctl/telemetri (login tiap menit dari smknuda2). Jangan di-disable/dihapus — netctl mati kalau admin hilang. |
| muse | hatch | SHA256:UY918miE... | Kunci Mus. |

Catatan: log RouterOS hanya mencatat alamat sumber dan user, bukan kunci mana yang dipakai. Identitas kunci di atas dipastikan lewat pencocokan fingerprint, bukan lewat log.

## 4. Yang masih menggantung

- Kunci SSH `admin` di CRS309 (1 kunci ed25519) — rencana Beng menonaktifkan SSH admin, belum diputuskan hapus key saja atau matikan service. Hati-hati: kunci itu kemungkinan dipakai nomena untuk login SSH.
- Rollback GGC-02..06 dan 08 ke mode harian (menunggu susulan 11 Des selesai + perintah Beng). GGC-01 sudah selesai sebagai pilot.
- Hapus grup PROKTOR + user proktor1/proktor2 pasca-ujian.
- Opsi A vs B panel netctl (tombol hapus WAN) — belum dipilih Beng.

## 5. Fokus berikut

- Netctl untuk tiap router/ONT (GGC) — satu pintu kendali dari netctl.
- Rencana rollback pasca-ujian ada di `docs/BRIEF_ROLLBACK_HARIAN_PASCA_UJIAN_11DES2026.md`.
