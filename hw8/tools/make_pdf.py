#!/usr/bin/env python
"""Сборка PDF-версии отчёта HW8 из reports/report.md.

Markdown -> HTML (python-markdown: tables/fenced_code/toc) -> печать в PDF через
headless Edge/Chrome -> номера страниц в содержании (второй проход) ->
нумерация страниц (pypdf + reportlab).

    python tools/make_pdf.py
    python tools/make_pdf.py --browser "C:/Program Files/Google/Chrome/Application/chrome.exe"

Результат: reports/report.pdf (в git) и reports/report.html (промежуточный файл вёрстки).
"""
from __future__ import annotations

import argparse
import html
import pathlib
import re
import subprocess
import sys
import tempfile

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
MD = ROOT / "reports" / "report.md"
HTML = ROOT / "reports" / "report.html"
PDF = ROOT / "reports" / "report.pdf"
PASS1 = ROOT / "reports" / "_pass1.pdf"

CSS = """
@page { size: A4; margin: 18mm 15mm 20mm 17mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45;
       color: #111; margin: 0; }
h1 { font-size: 23pt; line-height: 1.25; margin: 45mm 0 12pt; }
h1 + p { font-size: 10.5pt; margin: 3pt 0; color: #222; }
h2 { font-size: 14pt; margin: 16pt 0 7pt; page-break-before: always; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12pt 0 5pt; page-break-after: avoid; }
h4 { font-size: 10.5pt; margin: 10pt 0 4pt; page-break-after: avoid; }
p, li { orphans: 2; widows: 2; }
hr { border: 0; border-top: 0.6pt solid #bbb; margin: 12pt 0; }
table { width: 100%; border-collapse: collapse; font-size: 8.2pt; margin: 5pt 0 10pt;
        page-break-inside: auto; table-layout: fixed; }
thead { display: table-header-group; }
tr { page-break-inside: avoid; }
th, td { border: 0.6pt solid #666; padding: 2.6pt 3.5pt; vertical-align: top;
         text-align: left; overflow-wrap: anywhere; hyphens: auto; }
th { background: #ececec; font-weight: 600; }
td code, th code { font-size: 7.6pt; }
table.cols4 th:nth-child(1), table.cols4 td:nth-child(1) { width: 14%; }
table.cols4 th:nth-child(2), table.cols4 td:nth-child(2) { width: 7%; }
table.cols4 th:nth-child(3), table.cols4 td:nth-child(3) { width: 20%; }
table.cols4 th:nth-child(4), table.cols4 td:nth-child(4) { width: 59%; }
table.cols6 th:nth-child(1), table.cols6 td:nth-child(1) { width: 12%; }
table.cols6 th:nth-child(2), table.cols6 td:nth-child(2) { width: 6%; }
table.cols6 th:nth-child(3), table.cols6 td:nth-child(3) { width: 16%; }
table.cols6 th:nth-child(4), table.cols6 td:nth-child(4) { width: 34%; }
table.cols6 th:nth-child(5), table.cols6 td:nth-child(5) { width: 9%; }
table.cols6 th:nth-child(6), table.cols6 td:nth-child(6) { width: 23%; }
code { font-family: Consolas, "Courier New", monospace; font-size: 8.6pt;
       background: #f3f3f3; padding: 0 1.5pt; border-radius: 1.5pt; }
pre { background: #f7f7f7; border-left: 2pt solid #999; padding: 5pt 7pt; margin: 6pt 0;
      white-space: pre-wrap; overflow-wrap: anywhere; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: 8.3pt; }
blockquote { border-left: 3pt solid #bbb; margin: 6pt 0; padding: 2pt 0 2pt 8pt;
             color: #333; background: #fafafa; }
ul, ol { margin: 4pt 0 7pt; padding-left: 16pt; }
li { margin: 1.5pt 0; }
a { color: #114488; text-decoration: none; }
.toc { page-break-after: always; }
.toc-title { page-break-before: avoid; font-size: 14pt; margin: 0 0 8pt; }
.toc ul { list-style: none; padding-left: 0; margin: 0; }
.toc ul ul { padding-left: 14pt; font-size: 9.4pt; color: #222; }
.toc li { margin: 2.5pt 0; display: flex; align-items: baseline; }
.toc li .t { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.toc li .d { flex: 1; border-bottom: 0.5pt dotted #999; margin: 0 3pt; min-width: 8pt; }
.toc li .pg { font-variant-numeric: tabular-nums; color: #333; }
"""

HTML_TMPL = """<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<title>HW8 — SAST-анализ (Semgrep, Bandit)</title>
<style>{css}</style></head>
<body>
{toc}
{body}
</body></html>
"""

BROWSERS = [
    r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
]

FONTS = [
    r"C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
]


def render_toc(tokens: list[dict], page_map: dict[str, int] | None = None) -> str:
    """Содержание с отточием и номерами страниц (если они уже известны)."""
    def items(nodes: list[dict], nested: bool = False) -> str:
        out = []
        for node in nodes:
            name = html.escape(node["name"])
            pg = page_map.get(node["name"], "") if page_map else ""
            num = f'<span class="pg">{pg}</span>' if pg else '<span class="pg">&nbsp;</span>'
            out.append(
                f'<li><a class="t" href="#{node["id"]}">{name}</a>'
                f'<span class="d"></span>{num}</li>'
            )
            if node.get("children"):
                out.append(f"<ul>{items(node['children'], True)}</ul>")
        return "".join(out)

    return (
        '<div class="toc"><div class="toc-title">Содержание</div>'
        f"<ul>{items(tokens)}</ul></div>"
    )


def build_html(page_map: dict[str, int] | None = None) -> str:
    text = MD.read_text(encoding="utf-8")
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists", "attr_list"],
        extension_configs={"toc": {"toc_depth": "2-3", "title": "Содержание"}},
    )
    body = md.convert(text)

    # Класс по числу колонок: фиксированные ширины в CSS (cols4/cols6), иначе
    # Chrome сжимает узкие колонки «Строка» и «Приоритет» до нечитаемых.
    def tag_table(match: re.Match[str]) -> str:
        inner = match.group(1)
        return f'<table class="cols{inner.count("<th")}">{inner}</table>'

    body = re.sub(r"<table>(.*?)</table>", tag_table, body, flags=re.S)
    return HTML_TMPL.format(css=CSS, toc=render_toc(md.toc_tokens, page_map), body=body)


def find_browser(explicit: str | None) -> str:
    if explicit:
        return explicit
    for path in BROWSERS:
        if pathlib.Path(path).is_file():
            return path
    raise SystemExit('Не найден Edge/Chrome. Укажите путь: --browser "C:/.../msedge.exe"')


def print_pdf(browser: str, html_path: pathlib.Path, pdf_path: pathlib.Path) -> None:
    url = html_path.resolve().as_uri()
    base = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
            "--no-default-browser-check", f"--print-to-pdf={pdf_path}"]
    last = None
    for flag in ("--no-pdf-header-footer", "--print-to-pdf-no-header"):
        pdf_path.unlink(missing_ok=True)
        last = subprocess.run(base + [flag, url], capture_output=True, text=True)
        if pdf_path.is_file() and pdf_path.stat().st_size > 20_000:
            return
    raise SystemExit(
        "Не удалось напечатать PDF через браузер.\n"
        f"stdout: {(last.stdout or '')[-800:]}\nstderr: {(last.stderr or '')[-800:]}"
    )


def heading_pages(pdf_path: pathlib.Path, tokens: list[dict]) -> dict[str, int]:
    """Первый проход: на какой странице встречается каждый заголовок."""
    import pymupdf

    def flatten(nodes: list[dict]) -> list[dict]:
        out = []
        for node in nodes:
            out.append(node)
            out.extend(flatten(node.get("children") or []))
        return out

    def squash(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip()

    doc = pymupdf.open(pdf_path)
    pages = [squash(doc[i].get_text()) for i in range(doc.page_count)]
    # Страницы содержания содержат все заголовки — искать нужно после них.
    start = 0
    for idx, text in enumerate(pages):
        if text.startswith("Содержание"):
            start = idx + 1
    result: dict[str, int] = {}
    for node in flatten(tokens):
        needle = squash(node["name"])
        for idx in range(start, len(pages)):
            if needle in pages[idx]:
                result[node["name"]] = idx + 1
                break
    return result


def stamp_page_numbers(pdf_path: pathlib.Path) -> int:
    """Добавляет «стр. N из M» в правый нижний угол каждой страницы."""
    from pypdf import PdfReader, PdfWriter
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    font_path = next((p for p in FONTS if pathlib.Path(p).is_file()), None)
    if font_path is None:
        return 0
    pdfmetrics.registerFont(TTFont("DocFont", font_path))

    total = len(PdfReader(str(pdf_path)).pages)
    writer = PdfWriter(clone_from=str(pdf_path))
    with tempfile.TemporaryDirectory() as tmp:
        for i, page in enumerate(writer.pages, start=1):
            width = float(page.mediabox.width)
            height = float(page.mediabox.height)
            overlay_path = pathlib.Path(tmp) / f"ov{i}.pdf"
            c = canvas.Canvas(str(overlay_path), pagesize=(width, height))
            c.setFont("DocFont", 7.5)
            c.setFillColorRGB(0.45, 0.45, 0.45)
            c.drawRightString(width - 17 * mm, 9 * mm, f"стр. {i} из {total}")
            c.save()
            page.merge_page(PdfReader(str(overlay_path)).pages[0])
        with open(pdf_path, "wb") as fh:
            writer.write(fh)
    return total


def compress(pdf_path: pathlib.Path) -> None:
    """Сжатие: каждый штамп страницы встраивал свою копию шрифта (было ~2.6 МБ)."""
    import pymupdf

    tmp = pdf_path.with_suffix(".tmp.pdf")
    doc = pymupdf.open(pdf_path)
    doc.save(tmp, garbage=4, deflate=True, clean=True)
    doc.close()
    tmp.replace(pdf_path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", help="путь к msedge.exe/chrome.exe")
    args = ap.parse_args()

    if not MD.is_file():
        raise SystemExit(f"нет файла {MD}")
    browser = find_browser(args.browser)

    # Проход 1 — без номеров страниц в содержании, только чтобы узнать пагинацию.
    HTML.write_text(build_html(), encoding="utf-8")
    print_pdf(browser, HTML, PASS1)
    tokens = markdown.Markdown(
        extensions=["toc"], extension_configs={"toc": {"toc_depth": "2-3"}}
    )
    tokens.convert(MD.read_text(encoding="utf-8"))
    page_map = heading_pages(PASS1, tokens.toc_tokens)

    # Проход 2 — содержание с номерами страниц.
    HTML.write_text(build_html(page_map), encoding="utf-8")
    print_pdf(browser, HTML, PDF)
    PASS1.unlink(missing_ok=True)

    pages = stamp_page_numbers(PDF)
    compress(PDF)
    size = PDF.stat().st_size
    print(f"PDF: {PDF.relative_to(ROOT)} ({size // 1024} КБ, страниц: {pages or '?'}, "
          f"заголовков в содержании: {len(page_map)}/{sum(1 for _ in _flat(tokens.toc_tokens))})")

    import pypdf
    reader = pypdf.PdfReader(str(PDF))
    head_text = "\n".join((p.extract_text() or "") for p in reader.pages[:3])
    ok = "Практическая работа №8" in head_text
    print(f"Проверка: заголовок отчёта на первой странице — {'OK' if ok else 'НЕ НАЙДЕН'}")
    return 0 if ok else 1


def _flat(nodes: list[dict]) -> list[dict]:
    out = []
    for node in nodes:
        out.append(node)
        out.extend(_flat(node.get("children") or []))
    return out


if __name__ == "__main__":
    sys.exit(main())
