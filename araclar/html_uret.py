#!/usr/bin/env python3
"""
Ders anlatımlarını (.md) tarayıcıda okunacak biçimli HTML sayfalarına çevirir.

Kaynak her zaman .md dosyalarıdır; HTML'ler bu betikle ÜRETİLİR, elle düzenlenmez.
Bir ANLATIM.md'yi değiştirdikten sonra çalıştır:

  venv/bin/pip install markdown pygments      # bir kez
  venv/bin/python araclar/html_uret.py

Üretilenler:
  BASLA.html                       README'nin HTML'i: başlangıç sayfası, dersler listesi
  dersler/0X_*/ANLATIM.html        her ders: anlatım + uygulama + denemeler + (gizli) çözüm kodu
"""
import html
import re
from pathlib import Path

import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename, TextLexer

KOK = Path(__file__).resolve().parent.parent
DERS_DIZINLERI = sorted(p for p in (KOK / 'dersler').iterdir() if p.is_dir())
# Çözüm olarak sayfanın sonuna eklenecek dosya türleri (üretilen .waypoints gibi dosyalar hariç)
COZUM_UZANTILARI = {'.py', '.sh', '.sdf', '.txt'}

CSS = """
:root { --mavi:#1f5fa8; --acik:#eef4fb; --kenar:#d0d7de; --yazi:#1f2328; --gri:#57606a; }
* { box-sizing: border-box; }
body { margin:0; font-family: -apple-system, "Segoe UI", Ubuntu, Roboto, sans-serif; color:var(--yazi);
       line-height:1.65; font-size:17px; background:#f6f8fa; }
nav { position:sticky; top:0; z-index:10; background:var(--mavi); padding:10px 24px; display:flex;
      gap:18px; align-items:center; flex-wrap:wrap; box-shadow:0 1px 4px rgba(0,0,0,.2); }
nav a { color:#fff; text-decoration:none; font-weight:600; font-size:15px; opacity:.92; }
nav a:hover { opacity:1; text-decoration:underline; }
nav .bosluk { flex:1; }
main { max-width:960px; margin:24px auto 60px; background:#fff; padding:36px 48px;
       border:1px solid var(--kenar); border-radius:10px; }
h1 { color:var(--mavi); border-bottom:3px solid var(--mavi); padding-bottom:10px; margin-top:0; }
h2 { margin-top:2.2em; padding-bottom:6px; border-bottom:1px solid var(--kenar); }
h2[id^="uygulama"] { background:#e8f5e9; border:1px solid #a5d6a7; border-radius:8px; padding:10px 14px; color:#1b5e20; }
h2[id^="denemeler"] { background:#fff8e1; border:1px solid #ffe082; border-radius:8px; padding:10px 14px; color:#8a5a00; }
h2[id^="cozum"] { background:var(--acik); border:1px solid #b6cfee; border-radius:8px; padding:10px 14px; color:var(--mavi); }
h3 { margin-top:1.6em; }
a { color:var(--mavi); }
code { font-family: "SF Mono", Menlo, Consolas, monospace; font-size:.88em; background:#eff1f3;
       padding:.15em .4em; border-radius:4px; }
pre { background:#1e2430; color:#e6edf3; padding:14px 16px; border-radius:8px; overflow-x:auto;
      line-height:1.45; font-size:14px; }
pre code { background:none; padding:0; color:inherit; font-size:inherit; }
.codehilite { border-radius:8px; margin:1em 0; }
.codehilite pre { margin:0; }
table { border-collapse:collapse; margin:1em 0; width:100%; font-size:15px; display:block; overflow-x:auto; }
th, td { border:1px solid var(--kenar); padding:7px 11px; text-align:left; vertical-align:top; }
th { background:var(--acik); }
tr:nth-child(even) td { background:#fafbfc; }
blockquote { margin:1em 0; padding:10px 16px; background:#fff4e5; border-left:5px solid #f0a020;
             border-radius:0 8px 8px 0; color:#4a3a1a; }
blockquote p { margin:.3em 0; }
hr { border:none; border-top:1px dashed var(--kenar); margin:2.5em 0; }
details { border:1px solid #b6cfee; border-radius:8px; margin:1em 0; background:var(--acik); }
details summary { cursor:pointer; padding:10px 14px; font-weight:600; color:var(--mavi); }
details[open] summary { border-bottom:1px solid #b6cfee; }
details .icerik { padding:0 14px 6px; background:#fff; border-radius:0 0 8px 8px; }
.ipucu { color:var(--gri); font-size:15px; }
.alt-nav { display:flex; justify-content:space-between; margin-top:3em; padding-top:1em;
           border-top:1px solid var(--kenar); font-weight:600; }
@media (max-width:700px) { main { padding:20px 16px; margin:0; border-radius:0; } }
"""


def baslik_ve_id(metin):
    """'## UYGULAMA – Kendi dünyanı yaz' -> 'uygulama-kendi-dunyani-yaz' (Türkçe harfler sadeleşir)."""
    tablo = str.maketrans('çğıöşüÇĞİÖŞÜ', 'cgiosuCGIOSU')
    s = metin.translate(tablo).lower()
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s


def md_to_html(md_metni):
    # Bağlantılar: başka bir dersin .md'si -> .html, README -> BASLA.html
    md_metni = re.sub(r'\]\(([^)\s]*?)ANLATIM\.md\)', r'](\1ANLATIM.html)', md_metni)
    md_metni = re.sub(r'\]\(([^)\s]*?)README\.md\)', r'](\1BASLA.html)', md_metni)
    return markdown.markdown(
        md_metni,
        extensions=['tables', 'fenced_code', 'codehilite', 'toc', 'sane_lists'],
        extension_configs={
            'codehilite': {'noclasses': True, 'pygments_style': 'monokai', 'guess_lang': False},
            'toc': {'slugify': lambda v, sep: baslik_ve_id(v)},
        },
        output_format='html5')


def cozum_bloklari(ders_dizini):
    """uygulama/ altındaki dosyaları gizli (tıklayınca açılan) kod blokları olarak döndür."""
    parcalar = []
    for dosya in sorted((ders_dizini / 'uygulama').glob('*')):
        if dosya.suffix not in COZUM_UZANTILARI or not dosya.is_file():
            continue
        kod = dosya.read_text(encoding='utf-8')
        try:
            lexer = get_lexer_for_filename(dosya.name if dosya.suffix != '.sdf' else 'x.xml')
        except Exception:
            lexer = TextLexer()
        renkli = highlight(kod, lexer, HtmlFormatter(noclasses=True, style='monokai'))
        parcalar.append(
            f'<details><summary>Çözümü göster: <code>uygulama/{html.escape(dosya.name)}</code> '
            f'({kod.count(chr(10))} satır)</summary><div class="icerik">'
            f'<p class="ipucu">Önce kendin yazmayı dene. Dosyanın kendisi: '
            f'<a href="uygulama/{html.escape(dosya.name)}">uygulama/{html.escape(dosya.name)}</a></p>'
            f'{renkli}</div></details>')
    return '\n'.join(parcalar)


def sayfa(baslik, govde, nav_html, alt_nav=''):
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(baslik)}</title>
<style>{CSS}</style>
</head>
<body>
<nav>{nav_html}</nav>
<main>
{govde}
{alt_nav}
</main>
</body>
</html>
"""


def ders_basligi(ders_dizini):
    ilk = (ders_dizini / 'ANLATIM.md').read_text(encoding='utf-8').splitlines()[0]
    return ilk.lstrip('# ').strip()


def main():
    basliklar = [ders_basligi(d) for d in DERS_DIZINLERI]

    # --- Dersler ---
    for i, d in enumerate(DERS_DIZINLERI):
        md_metni = (d / 'ANLATIM.md').read_text(encoding='utf-8')
        govde = md_to_html(md_metni)
        # "Çözüm" başlığının hemen arkasına gizli kod bloklarını ekle
        cozum = cozum_bloklari(d)
        govde = re.sub(r'(<h2 id="cozum"[^>]*>.*?</h2>)', lambda m: m.group(1) + '\n' + cozum, govde, count=1)

        nav = ['<a href="../../BASLA.html">⌂ Ana sayfa</a>']
        for j, dd in enumerate(DERS_DIZINLERI):
            stil = ' style="text-decoration:underline"' if j == i else ''
            nav.append(f'<a href="../{dd.name}/ANLATIM.html"{stil} title="{html.escape(basliklar[j])}">Ders {j + 1}</a>')
        onceki = (f'<a href="../{DERS_DIZINLERI[i - 1].name}/ANLATIM.html">← {html.escape(basliklar[i - 1])}</a>'
                  if i > 0 else '<span></span>')
        sonraki = (f'<a href="../{DERS_DIZINLERI[i + 1].name}/ANLATIM.html">{html.escape(basliklar[i + 1])} →</a>'
                   if i + 1 < len(DERS_DIZINLERI) else '<a href="../../BASLA.html">Ana sayfa ⌂</a>')
        alt = f'<div class="alt-nav">{onceki}{sonraki}</div>'
        (d / 'ANLATIM.html').write_text(sayfa(basliklar[i], govde, ' '.join(nav), alt), encoding='utf-8')
        print(f"[ÜRETİLDİ] {d.relative_to(KOK)}/ANLATIM.html")

    # --- Başlangıç sayfası (README) ---
    md_metni = (KOK / 'README.md').read_text(encoding='utf-8')
    govde = md_to_html(md_metni)
    nav = ['<a href="BASLA.html">⌂ Ana sayfa</a>'] + [
        f'<a href="dersler/{d.name}/ANLATIM.html" title="{html.escape(basliklar[j])}">Ders {j + 1}</a>'
        for j, d in enumerate(DERS_DIZINLERI)]
    (KOK / 'BASLA.html').write_text(sayfa('Otonom Uçuş Eğitimi', govde, ' '.join(nav)), encoding='utf-8')
    print("[ÜRETİLDİ] BASLA.html")


if __name__ == '__main__':
    main()
