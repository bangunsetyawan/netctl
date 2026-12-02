#!/usr/bin/env python3
"""Generator Poster A4 PDF Wi-Fi & Aturan Ujian ASAS Ganjil 2026/2027 — SMK NU Darussalam."""

import argparse
import base64
import html
import subprocess
import tempfile
from pathlib import Path

ROOMS = [
    {"no": 1, "ssid": "CBT_RUANG_1", "password": "smknuda1"},
    {"no": 2, "ssid": "CBT_RUANG_2", "password": "smknuda2"},
    {"no": 3, "ssid": "CBT_RUANG_3", "password": "smknuda3"},
    {"no": 4, "ssid": "CBT_RUANG_4", "password": "smknuda4"},
    {"no": 5, "ssid": "CBT_RUANG_5", "password": "smknuda5"},
    {"no": 6, "ssid": "CBT_RUANG_6", "password": "smknuda6"},
    {"no": 7, "ssid": "CBT_RUANG_7", "password": "smknuda7"},
    {"no": 8, "ssid": "CBT_RUANG_8", "password": "smknuda8"},
    {"no": 9, "ssid": "CBT_RUANG_9", "password": "smknuda9"},
]

CBT_ADDR = "10.10.10.10"
CHROME_BIN = "/home/nomena/.local/bin/google-chrome"


def make_wifi_qr_svg_data_uri(ssid: str, password: str) -> str:
    esc_s = ssid.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
    esc_p = password.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
    payload = f"WIFI:T:WPA;S:{esc_s};P:{esc_p};;"
    svg_bytes = subprocess.check_output(
        ["qrencode", "-t", "SVG", "-l", "M", "-m", "1", "--svg-path", payload],
        timeout=10,
    )
    b64 = base64.b64encode(svg_bytes).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def render_room_page(room: dict) -> str:
    qr_uri = make_wifi_qr_svg_data_uri(room["ssid"], room["password"])
    no = room["no"]
    ssid = html.escape(room["ssid"])
    pw = html.escape(room["password"])

    return f"""
    <section class="page">
      <header class="header">
        <div class="school">SMK NU DARUSSALAM • SRONO, BANYUWANGI</div>
        <h1>ASESMEN SUMATIF AKHIR SEMESTER GANJIL</h1>
        <div class="year">Tahun 2026/2027 &nbsp;•&nbsp; <span class="room-tag">RUANG {no}</span></div>
      </header>

      <main class="content">
        <div class="qr-section">
          <div class="qr-frame">
            <img src="{qr_uri}" alt="QR Wi-Fi {ssid}" />
          </div>
          <div class="qr-hint">Pindai QR Code di atas untuk sambung Wi-Fi Ruang {no}</div>
        </div>

        <div class="access-block">
          <div class="access-label">AKSES UJIAN (KETIK DI BROWSER)</div>
          <div class="access-ip">{CBT_ADDR}</div>
        </div>

        <div class="cred-card">
          <div class="cred-item">
            <span class="cred-key">NAMA WIFI</span>
            <span class="cred-val ssid">{ssid}</span>
          </div>
          <div class="cred-divider"></div>
          <div class="cred-item">
            <span class="cred-key">PASSWORD</span>
            <span class="cred-val pass">{pw}</span>
          </div>
        </div>

        <div class="rules-box">
          <div class="rules-title">Aturan &amp; Pengaturan HP Sebelum Ujian</div>
          <ol class="rules-list">
            <li>
              <span class="num">1.</span>
              <span class="txt">Wajib aktifkan <strong>Mode Pesawat</strong>, lalu nyalakan <strong>WiFi saja</strong> dan sambungkan ke WiFi Ruang Ujian.</span>
            </li>
            <li>
              <span class="num">2.</span>
              <span class="txt"><strong>Dilarang menghidupkan Paket Data</strong> atau menyambung ke hotspot lain selama ujian berlangsung.</span>
            </li>
            <li>
              <span class="num">3.</span>
              <span class="txt"><strong>Dilarang keluar halaman</strong>, membuka aplikasi lain, split-screen, atau screenshot. Semua aktivitas perpindahan dan jaringan tercatat di log sistem pengawas.</span>
            </li>
            <li>
              <span class="num">4.</span>
              <span class="txt"><strong>Login sesuai Kartu Peserta.</strong> Jika koneksi terputus atau ada kendala, segera lapor Pengawas Ruang.</span>
            </li>
            <li>
              <span class="num">5.</span>
              <span class="txt"><strong>Berdo'a sebelum mengerjakan soal</strong> — kerjakan dengan jujur dan percaya diri.</span>
            </li>
          </ol>
        </div>
      </main>

      <footer class="footer">
        <span>Panitia Ujian CBT • SMK NU Darussalam</span>
      </footer>
    </section>
    """


def build_html(rooms: list[dict]) -> str:
    pages = "\n".join(render_room_page(r) for r in rooms)
    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8" />
<title>Poster Wi-Fi &amp; Aturan ASAS Ganjil 2026/2027 — SMK NU Darussalam</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 0;
  }}
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  body {{
    font-family: 'Arial', 'Liberation Sans', 'Roboto', 'Noto Sans', sans-serif;
    background: #ffffff;
    color: #000000;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .page {{
    width: 210mm;
    height: 297mm;
    display: flex;
    flex-direction: column;
    page-break-after: always;
    overflow: hidden;
    background: #ffffff;
    padding: 9.5mm 14mm 7mm;
  }}
  .page:last-child {{
    page-break-after: auto;
  }}

  /* Header — bersih tanpa warna blok */
  .header {{
    text-align: center;
    padding-bottom: 3.5mm;
    border-bottom: 1.8pt solid #0f172a;
  }}
  .school {{
    font-size: 10pt;
    letter-spacing: 1.4px;
    font-weight: 700;
    color: #334155;
    margin-bottom: 1.5mm;
  }}
  .header h1 {{
    font-size: 18.5pt;
    font-weight: 900;
    letter-spacing: 0.3px;
    color: #000000;
    margin-bottom: 1.5mm;
  }}
  .year {{
    font-size: 13pt;
    font-weight: 700;
    color: #1e293b;
  }}
  .room-tag {{
    font-size: 15pt;
    font-weight: 900;
    color: #000000;
  }}

  /* Main content */
  .content {{
    flex: 1;
    padding-top: 4.5mm;
    padding-bottom: 3mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 4mm;
  }}

  /* QR Section — FOKUS BESAR */
  .qr-section {{
    text-align: center;
  }}
  .qr-frame {{
    display: inline-block;
    padding: 3mm;
    border: 1.4pt solid #0f172a;
    border-radius: 3mm;
    background: #ffffff;
  }}
  .qr-frame img {{
    display: block;
    width: 90mm;
    height: 90mm;
  }}
  .qr-hint {{
    margin-top: 2mm;
    font-size: 9.5pt;
    font-weight: 600;
    color: #334155;
  }}

  /* Blok Sendiri Akses Ujian 10.10.10.10 di bawah QR Code */
  .access-block {{
    border: 2pt solid #0f172a;
    border-radius: 3.5mm;
    padding: 3mm 6mm 3.5mm;
    text-align: center;
    background: #f8fafc;
  }}
  .access-label {{
    font-size: 10pt;
    font-weight: 800;
    letter-spacing: 1.1px;
    color: #334155;
    margin-bottom: 1mm;
  }}
  .access-ip {{
    font-family: 'Arial', 'Liberation Sans', 'Roboto', 'Noto Sans', sans-serif;
    font-size: 36pt;
    font-weight: 900;
    letter-spacing: 1.5px;
    color: #000000;
    line-height: 1.1;
  }}

  /* Kartu Nama WiFi & Password (2 kolom rapi) */
  .cred-card {{
    border: 1.3pt solid #334155;
    border-radius: 3mm;
    padding: 3.5mm 7mm;
    display: flex;
    align-items: center;
    justify-content: space-around;
    background: #ffffff;
  }}
  .cred-item {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1mm;
  }}
  .cred-divider {{
    width: 1pt;
    height: 14mm;
    background: #cbd5e1;
  }}
  .cred-key {{
    font-size: 9.5pt;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: #475569;
    font-weight: 700;
  }}
  .cred-val {{
    font-family: 'Arial', 'Liberation Sans', 'Roboto', 'Noto Sans', sans-serif;
    font-weight: 800;
    letter-spacing: 0.4px;
  }}
  .cred-val.ssid {{
    font-size: 21pt;
    color: #000000;
  }}
  .cred-val.pass {{
    font-size: 24pt;
    color: #15803d;
  }}

  /* Rules Box */
  .rules-box {{
    border: 1.2pt solid #334155;
    border-radius: 3mm;
    padding: 3.2mm 6mm 3.8mm;
    background: #ffffff;
  }}
  .rules-title {{
    font-size: 11.5pt;
    font-weight: 800;
    color: #000000;
    padding-bottom: 1.8mm;
    margin-bottom: 2.2mm;
    border-bottom: 1pt solid #cbd5e1;
    text-transform: uppercase;
    letter-spacing: 0.3px;
  }}
  .rules-list {{
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 2mm;
  }}
  .rules-list li {{
    display: flex;
    align-items: flex-start;
    gap: 2.5mm;
    font-size: 10pt;
    line-height: 1.36;
    color: #0f172a;
  }}
  .rules-list .num {{
    flex: 0 0 5.2mm;
    font-weight: 800;
    color: #000000;
  }}
  .rules-list .txt {{
    flex: 1;
  }}

  /* Footer */
  .footer {{
    border-top: 0.8pt solid #94a3b8;
    padding-top: 2mm;
    text-align: center;
    font-size: 8.5pt;
    color: #475569;
    font-weight: 600;
  }}
</style>
</head>
<body>
{pages}
</body>
</html>
"""


def render_pdf(rooms: list[dict], out_pdf: Path):
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    html_str = build_html(rooms)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_str)
        html_path = Path(tf.name)
    try:
        subprocess.run(
            [
                CHROME_BIN,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={out_pdf}",
                html_path.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
    finally:
        html_path.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int, help="Generate hanya 1 ruang (1..9) sebagai contoh")
    ap.add_argument("--out", type=Path, help="Path file PDF output")
    args = ap.parse_args()

    out_dir = Path("docs/poster-ujian")
    if args.only:
        sel = [r for r in ROOMS if r["no"] == args.only]
        if not sel:
            raise SystemExit(f"Ruang {args.only} tidak ditemukan (1..9)")
        out_pdf = args.out or (out_dir / f"POSTER_UJIAN_RUANG_{args.only}_CONTOH.pdf")
        render_pdf(sel, out_pdf)
        print(f"OK: {out_pdf}")
    else:
        out_pdf = args.out or (out_dir / "POSTER_UJIAN_9_RUANG_A4.pdf")
        render_pdf(ROOMS, out_pdf)
        print(f"OK: {out_pdf} (9 halaman A4)")


if __name__ == "__main__":
    main()
