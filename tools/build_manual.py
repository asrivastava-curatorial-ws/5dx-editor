#!/usr/bin/env python3
"""The user manual as one file: docs/manual/*.md -> 5Dx-Editor-Manual.pdf (and .html).

    sudo apt install pandoc
    pip install playwright pypdf && playwright install chromium      # for the PDF only
    python tools/build_manual.py                    # -> docs/5Dx-Editor-Manual.pdf
    python tools/build_manual.py --html -o /tmp     # -> also the same as one HTML file, in another folder

The chapters are the files of docs/manual in the order of their names; each begins with one "# heading". They are
ordinary Markdown, readable on GitHub as they are, with these habits:

    **Button**                what is written on a button, a switch or a field (it is drawn as one)
    __important__             bold text that is not a button
    *Show ▸ Theatre*          a page or a menu entry
    `Ctrl+K`                  a key (it is drawn as one)
    ① ② … ㉟                  the numbers on the picture above
    > [!NOTE]                 a box; also [!TIP] and [!WARNING]
    <div class="beside">      a tall picture with the text beside it (an empty line after it and before </div>); also "duo" and "trio"
                              for pictures side by side, "ref" for tables whose commands must not break,
                              "menus" for tables with columns of the same width
    ![words](images/x.jpg)    alone in a paragraph: a picture, with the words below it
    <!-- page -->             a new page in the PDF
    <!-- code: files/x.gd --> a file of docs/manual, as it is; <!-- svg: images/x.svg --> a drawing
    <!-- part: Hardware -->   after a chapter's heading: a new part begins here, with this name in the contents

The pictures in docs/manual/images are taken from the running program.
"""
from __future__ import annotations

import argparse
import base64
import html
import mimetypes
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CHAPTERS = ROOT / "docs" / "manual"
FONTS = ROOT / "src" / "fivedx_studio" / "gui" / "fonts"
NAME = "5Dx-Editor-Manual"
NUMBERS = {chr(0x2460 + i): i + 1 for i in range(20)} | {chr(0x3251 + i): i + 21 for i in range(15)}
KEY = re.compile(r"^(?:(?:Ctrl|Shift|Alt|Win)\s*\+\s*)*(?:Ctrl|Shift|Alt|Space|Home|End|Del|Esc|Enter|Tab|F\d{1,2}|Win|Page Up|Page Down|[A-Z0-9]|[+−,]|[←→↑↓]|Wheel|Click|Drag|Double-click|Right-click)$")
WIDEST = 90                                                  # characters of code on one line of the page
BOX = {"NOTE": ("note", "Good to know"), "TIP": ("tip", "Tip"), "WARNING": ("warn", "Take care")}


def version() -> str:
    return (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def data_uri(path: Path) -> str:
    kind = {".ttf": "font/ttf", ".woff2": "font/woff2"}.get(path.suffix) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


class Chapter:
    def __init__(self, path: Path, number: int) -> None:
        self.path, self.number, self.key = path, number, path.stem
        self.text = path.read_text(encoding="utf-8")
        found = re.match(r"# (.+)", self.text)
        if not found:
            raise SystemExit(f"{path.name}: does not begin with '# heading'")
        self.title = found.group(1).strip()
        self.sections: list[tuple[str, str]] = []            # (id, heading) of its "## headings"
        part = re.search(r"<!-- part: (.+?) -->", self.text)
        self.part = part.group(1) if part else ""            # the part of the manual that begins with this chapter

    def body(self) -> str:
        out = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none", "--syntax-highlighting=none"] if pandoc_new() else
                             ["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none", "--no-highlight"],
                             input=self._plain_bold(self.text), capture_output=True, text=True, check=True).stdout
        out = re.sub(r'<(h[1-6]) id="([^"]+)"', lambda m: f'<{m[1]} id="{self.key}--{m[2]}"', out)
        out = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{self.key}--{m[1]}"', out)
        out = re.sub(r'href="([\w-]+)\.md(?:#([^"]*))?"', lambda m: f'href="#{m[1]}' + (f'--{m[2]}"' if m[2] else '"'), out)
        out = re.sub(r'<a href="(?!#|https?:)[^"]*">(.*?)</a>', r"\1", out)                 # a file of the source: no link here
        out = re.sub(r"<h1 id=\"[^\"]+\">", f'<h1 id="{self.key}"><span class="no">{self.number}</span>', out, count=1)
        out = re.sub(r"<!-- page -->", '<div class="page"></div>', out)
        out = re.sub(r"<!-- code: ([\w./-]+) -->", self._file, out)
        out = re.sub(r"<blockquote>\s*<p>\[!(NOTE|TIP|WARNING)\]\s*(.*?)</blockquote>", self._box, out, flags=re.S)
        out = re.sub(r"<p>(<img [^>]*?/?>)</p>", self._figure, out)
        out = re.sub(r'(<div class="beside[^"]*">\s*<figure>.*?</figure>)(.*?)</div>', r'\1<div>\2</div></div>', out, flags=re.S)
        out = re.sub(r"<td.*?</td>", lambda m: re.sub(r"<strong>([^<]+)\.</strong>", r"<strong>\1</strong>", m[0]), out, flags=re.S)
        out = re.sub(r"<strong>([^<]+)\.</strong>", r"<strong>\1</strong>.", out)         # no full stop inside a button
        out = re.sub(r'src="(images/[^"]+)"', lambda m: f'src="{data_uri(CHAPTERS / m[1])}"', out)
        out = re.sub(r"<!-- svg: ([\w./-]+) -->", lambda m: f'<figure class="drawing">{(CHAPTERS / m[1]).read_text(encoding="utf-8")}</figure>', out)
        out = re.sub(r"<code>([^<]+)</code>", self._key, out)
        out = re.sub(r"(?<=\d) (?=(?:%|°|mm|cm|m|s|ms|Hz|MB|GB|V|A|µF|Ω|kΩ)(?![\w²]))", "\u00a0", out)       # "30 %" stays together
        out = re.sub("[" + "".join(NUMBERS) + "]", lambda m: f'<b class="n">{NUMBERS[m[0]]}</b>', out)
        self.sections = [(m[1], re.sub(r"<[^>]+>", "", m[2])) for m in re.finditer(r'<h2 id="([^"]+)">(.*?)</h2>', out)]
        return f'<section class="chapter" id="s-{self.key}" style="page: c{self.number}">\n{out}\n</section>\n'

    @staticmethod
    def _file(m: re.Match[str]) -> str:
        text = (CHAPTERS / m[1]).read_text(encoding="utf-8").replace("\t", "    ").rstrip()
        long = [line for line in text.splitlines() if len(line) > WIDEST]
        if long:
            print(f"note: {m[1]}: a line with {len(long[0])} characters is folded: {long[0][:50]} ...", file=sys.stderr)
        return f'<pre class="long"><code>{html.escape(text, quote=False)}</code></pre>'

    def _plain_bold(self, text: str) -> str:
        """__words__ as <b>, so that they do not look like a button; code stays as it is."""
        parts = re.split(r"(^```.*?^```|`[^`\n]+`)", text, flags=re.S | re.M)
        for line in "\n".join(parts[1::2]).splitlines():
            if len(line) > WIDEST:
                print(f"note: {self.path.name}: a line of code with {len(line)} characters is folded: {line[:50]} ...", file=sys.stderr)
        return "".join(p if k % 2 else re.sub(r"__([^_\n]+)__", r"<b>\1</b>", p) for k, p in enumerate(parts))

    @staticmethod
    def _box(m: re.Match[str]) -> str:
        kind, title = BOX[m[1]]
        return f'<div class="box {kind}"><p class="kind">{title}</p>\n<p>{m[2].strip()}</div>'

    @staticmethod
    def _figure(m: re.Match[str]) -> str:
        words = re.search(r'alt="([^"]*)"', m[1])
        picture = re.sub("[" + "".join(NUMBERS) + "]", lambda k: f"{NUMBERS[k[0]]}:", m[1])          # (in an attribute they stay text)
        return f"<figure>{picture}" + (f"<figcaption>{words[1]}</figcaption>" if words and words[1] else "") + "</figure>"

    @staticmethod
    def _key(m: re.Match[str]) -> str:
        word = html.unescape(m[1])
        if not KEY.match(word):
            return m[0]
        keys = [*word[:-2].split("+"), "+"] if word.endswith("++") else [word] if word == "+" else word.split("+")
        return "+".join(f"<kbd>{html.escape(k)}</kbd>" for k in keys)


def pandoc_new() -> bool:
    """Whether pandoc knows --syntax-highlighting (3.8 and later) in place of --no-highlight."""
    if not hasattr(pandoc_new, "answer"):
        said = subprocess.run(["pandoc", "--version"], capture_output=True, text=True, check=True).stdout.split()[1].split(".")
        pandoc_new.answer = (int(said[0]), int(said[1])) >= (3, 8)  # type: ignore[attr-defined]
    return bool(pandoc_new.answer)  # type: ignore[attr-defined]


CSS = """
@font-face { font-family: "Inter"; font-weight: 400; src: url(FONT:Inter-Regular.ttf); }
@font-face { font-family: "Inter"; font-weight: 600; src: url(FONT:Inter-SemiBold.ttf); }
@font-face { font-family: "JetBrains Mono"; font-weight: 400; src: url(FONT:JetBrainsMono-Regular.ttf); }
@font-face { font-family: "JetBrains Mono"; font-weight: 700; src: url(FONT:JetBrainsMono-Bold.ttf); }
:root { --ink: #1f2328; --soft: #59636e; --line: #d1d9e0; --thin: #e4e8ec; --back: #f6f8fa; --aqua: #0b7b8a; --dark: #0f1217;
        --mono: "JetBrains Mono", ui-monospace, monospace; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0 auto; max-width: 56rem; padding: 0 1.4rem 4rem; color: var(--ink); background: #fff;
       font: 16px/1.55 "Inter", "Segoe UI", system-ui, sans-serif; font-feature-settings: "tnum"; }
h1, h2, h3, h4 { font-family: var(--mono); font-weight: 700; line-height: 1.25; letter-spacing: -0.02em; break-after: avoid; }
h1 { font-size: 1.95rem; margin: 3.6rem 0 0.5rem; padding-top: 1.3rem; border-top: 3px solid var(--ink); }
h1 .no { color: var(--aqua); margin-right: 0.6em; }
h2 { font-size: 1.28rem; margin: 2.1rem 0 0.5rem; }
h3 { font-size: 1.02rem; margin: 1.5rem 0 0.35rem; }
h4 { font-size: 0.95rem; margin: 1.1rem 0 0.2rem; }
h1 + p { font-size: 1.1rem; line-height: 1.5; color: var(--soft); margin: 0 0 1.2rem; }
p { margin: 0.55rem 0; }
ul, ol { margin: 0.55rem 0; padding-left: 1.45rem; } ol:has(> li:nth-child(10)) { padding-left: 1.85rem; }
li { margin: 0.22rem 0; }
li > p { margin: 0.25rem 0; }
a { color: var(--aqua); text-decoration: none; }
strong { font-weight: 600; background: var(--back); border: 1px solid var(--line); border-radius: 5px; padding: 0.02em 0.36em 0.06em; font-size: 0.93em;
         box-decoration-break: clone; -webkit-box-decoration-break: clone; }
td:first-child strong, th strong, .box .kind strong { background: none; border: 0; padding: 0; font-size: 1em; }
b { font-weight: 600; }
em { font-style: normal; color: var(--aqua); font-weight: 600; font-size: 0.97em; }
code, kbd, pre { font-variant-ligatures: none; font-feature-settings: "calt" 0, "liga" 0; }
code { font-family: var(--mono); font-size: 0.86em; background: var(--back); border-radius: 4px; padding: 0.08em 0.3em; overflow-wrap: anywhere; }
kbd { font-family: var(--mono); font-size: 0.8em; border: 1px solid #afb8c1; border-bottom-width: 2px; border-radius: 5px; padding: 0.04em 0.38em; background: #fff; white-space: nowrap; }
pre { background: var(--back); border: 1px solid var(--line); border-radius: 8px; padding: 0.7rem 0.9rem; margin: 0.7rem 0; overflow-x: auto; break-inside: avoid; line-height: 1.5; }
pre.long { break-inside: auto; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
pre code { background: none; padding: 0; font-size: 0.82rem; overflow-wrap: normal; }
table { border-collapse: collapse; width: 100%; margin: 0.7rem 0 1rem; font-size: 0.92rem; line-height: 1.45; }
th, td { text-align: left; vertical-align: top; padding: 0.27rem 0.8rem 0.31rem 0; border-bottom: 1px solid var(--thin); }
th { border-bottom: 1.5px solid var(--ink); font-size: 0.86rem; }
thead:not(:has(th:not(:empty))) { display: none; }
table:has(thead th:not(:empty)) { }
tr { break-inside: avoid; }
td:first-child:has(> b.n) { width: 2.3rem; white-space: nowrap; }
.n { display: inline-flex; align-items: center; justify-content: center; width: 1.5em; height: 1.5em; border-radius: 50%; background: #ffb224; color: #14171d;
     font: 700 0.78em/1 var(--mono); letter-spacing: -0.04em; vertical-align: 0.06em; }
figure { margin: 0.8rem 0; break-inside: avoid; }
figure img { display: block; width: 100%; border-radius: 8px; border: 1px solid #2b313b; }
figure.drawing svg { display: block; width: 100%; height: auto; }
figcaption { font-size: 0.84rem; line-height: 1.4; color: var(--soft); margin-top: 0.4rem; }
.beside { display: grid; grid-template-columns: 17.5rem 1fr; gap: 1.4rem; align-items: start; margin: 0.9rem 0; }
.beside > figure { margin: 0; }
.beside > div > :first-child { margin-top: 0; }
.beside.narrow { grid-template-columns: 14rem 1fr; } .beside.wide { grid-template-columns: 24rem 1fr; }
.trio { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; align-items: start; margin: 0.9rem 0; }
.duo { display: grid; grid-template-columns: repeat(2, 1fr); gap: 1.2rem; align-items: start; margin: 0.9rem 0; }
.duo.phone { grid-template-columns: 12rem 1fr; }
.small figure img { width: 72%; }
.trio figure, .duo figure { margin: 0; }
.menus table { table-layout: fixed; } .menus th:nth-child(1) { width: 47%; } .menus th:nth-child(2) { width: 21%; }
.ref code { white-space: nowrap; } .ref td { padding-top: 0.24rem; padding-bottom: 0.27rem; }
.box { border: 1px solid var(--line); border-left: 4px solid var(--aqua); border-radius: 8px; background: #f3fafb; padding: 0.65rem 1rem 0.7rem; margin: 1rem 0; break-inside: avoid; }
.box p { margin: 0.25rem 0; } .box ul, .box ol { margin: 0.3rem 0; }
.box .kind { font: 700 0.86rem/1.3 var(--mono); color: var(--aqua); margin: 0 0 0.2rem; }
.box.warn { border-left-color: #d1410c; background: #fff6f1; } .box.warn .kind { color: #bc3a08; }
.box.tip { border-left-color: #1a7f37; background: #f3faf5; } .box.tip .kind { color: #1a7f37; }
.keep { break-inside: avoid; }
.page { display: none; }
.cover { background: var(--dark); color: #fff; margin: 0 -1.4rem 2rem; padding: 3.2rem 2.2rem 2.2rem; }
.cover .mark { width: 4.2rem; height: 4.2rem; }
.cover h1 { border: 0; padding: 0; margin: 1.6rem 0 0.2rem; font-size: 2.9rem; color: #fff; }
.cover p { font-size: 1.15rem; color: #b8c0cc; margin: 0.3rem 0; }
.cover img { width: 100%; border-radius: 10px; margin-top: 1.8rem; display: block; border: 1px solid #2b313b; }
.contents { columns: 2; column-gap: 2.6rem; font-size: 0.95rem; }
.contents > div { break-inside: avoid; margin: 0 0 0.85rem; }
.contents .part { font: 700 0.8rem/1.3 var(--mono); color: #fff; background: var(--dark); border-radius: 4px; padding: 0.18rem 0.5rem 0.22rem; margin: 0.2rem 0 0.55rem; }
.contents a { display: flex; gap: 0.5rem; align-items: baseline; color: var(--ink); }
.contents a.c { font: 700 0.98rem/1.5 var(--mono); letter-spacing: -0.02em; }
.contents a.c i { font-style: normal; color: var(--aqua); min-width: 1.35rem; }
.contents a.s { color: var(--soft); padding-left: 1.85rem; line-height: 1.5; font-size: 0.92em; }
.contents a u { text-decoration: none; margin-left: auto; color: var(--soft); font: 400 0.85rem/1.5 var(--mono); }
@media (max-width: 46rem) { .beside, .beside.narrow, .duo { display: block; } .trio { grid-template-columns: 1fr; } .contents { columns: 1; } .cover h1 { font-size: 2.1rem; }
       table { display: block; overflow-x: auto; } .beside > figure { max-width: 22rem; margin-bottom: 0.8rem; } }
@media print {
  body { max-width: none; padding: 0; font-size: 11pt; line-height: 1.47; }
  h1 { font-size: 20pt; margin-top: 0; break-before: page; }
  h2 { font-size: 13.5pt; margin-top: 13pt; } h3 { font-size: 11.5pt; margin-top: 10pt; } h4 { font-size: 11pt; }
  h1 + p { font-size: 12pt; }
  table { font-size: 9.8pt; line-height: 1.4; } th { font-size: 9.2pt; } pre code { font-size: 8.8pt; } figcaption { font-size: 9pt; }
  pre code { white-space: pre-wrap; overflow-wrap: anywhere; }
  p:has(+ pre), p:has(+ table), p:has(+ ul), p:has(+ ol), p:has(+ figure), p:has(+ div) { break-after: avoid; }
  .beside { grid-template-columns: 68mm 1fr; gap: 6mm; } .beside.narrow { grid-template-columns: 56mm 1fr; } .beside.wide { grid-template-columns: 96mm 1fr; }
  .duo.phone { grid-template-columns: 40mm 1fr; }
  .cover { margin: 0; height: 297mm; overflow: hidden; padding: 30mm 20mm 0; page: cover; }
  .cover h1 { font-size: 38pt; break-before: auto; } .cover p { font-size: 14pt; }
  .front { page: front; break-before: page; } .front h1 { break-before: auto; } .contents { font-size: 9.2pt; } .contents a.c { font-size: 9.6pt; line-height: 1.35; } .contents a.s { line-height: 1.36; } .contents a u { font-size: 8.4pt; line-height: 1.35; } .contents > div { margin-bottom: 7pt; }
  .chapter, .front { padding-right: 2mm; }
  .page { display: block; break-after: page; height: 0; } .page + h2, .page + h3 { margin-top: 0; }
}
/* 2 mm of the right margin belong to the text: a button's name that breaks at the end of a line stands out a little,
   and one thing wider than the page would make Chromium print everything smaller. */
@page { size: A4; margin: 18mm 14.3mm 17mm 16.4mm; }
@page cover { margin: 0; }
"""
MARGINS = """@page {name} {{ @top-left {{ content: "{left}"; font: 400 8.5pt "JetBrains Mono"; color: #59636e; padding-bottom: 5mm; vertical-align: bottom; }}
  @top-right {{ content: "{right}"; font: 400 8.5pt "JetBrains Mono"; color: #59636e; padding: 0 2mm 5mm 0; vertical-align: bottom; }}
  @bottom-right {{ content: counter(page); font: 700 9pt "JetBrains Mono"; color: #1f2328; padding: 5mm 2mm 0 0; vertical-align: top; }} }}
"""


def mark() -> str:
    svg = (ROOT / "packaging" / "appimage" / "5dx-editor.svg").read_text(encoding="utf-8")
    return re.sub(r"<svg ", '<svg class="mark" ', svg[svg.index("<svg"):], count=1)


def contents(chapters: list[Chapter], pages: dict[str, int]) -> str:
    def number(key: str) -> str:
        return f"<u>{pages[key]}</u>" if key in pages else ""
    out = []
    for c in chapters:
        out.append("<div>" + (f'<p class="part">{html.escape(c.part)}</p>' if c.part else "") + f'<a class="c" href="#{c.key}"><i>{c.number}</i>{html.escape(c.title)}{number(c.key)}</a>'
                   + "".join(f'<a class="s" href="#{key}">{title}{number(key)}</a>' for key, title in c.sections) + "</div>")
    return '<nav class="contents">' + "\n".join(out) + "</nav>"


def page(chapters: list[Chapter], bodies: list[str], pages: dict[str, int]) -> str:
    css = re.sub(r"FONT:([\w.-]+)", lambda m: data_uri(FONTS / m[1]), CSS)
    head = f"5Dx Editor {version()}"
    css += MARGINS.format(name="front", left=head, right="Contents")
    css += "".join(MARGINS.format(name=f"c{c.number}", left=head, right=c.title.replace('"', "'")) for c in chapters)
    front = (CHAPTERS / "front.html").read_text(encoding="utf-8") if (CHAPTERS / "front.html").is_file() else ""
    cover = CHAPTERS / "images" / "cover.jpg"
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{head}: user manual</title><style>{css}</style></head><body>\n"
            f'<div class="cover">{mark()}<h1>5Dx Editor</h1><p>User manual, version {version()}</p>'
            + (f'<img src="{data_uri(cover)}" alt="The window of 5Dx Editor">' if cover.is_file() else "") + "</div>\n"
            f'<div class="front">{front}<h1 id="contents">Contents</h1>{contents(chapters, pages)}</div>\n' + "".join(bodies) + "</body></html>\n")


def print_pdf(text: str, target: Path) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:                                   # no browser from "playwright install": one of the system
            own = next((x for x in map(shutil.which, ("google-chrome", "chromium", "chromium-browser")) if x), None)
            if own is None:
                raise
            browser = p.chromium.launch(executable_path=own, args=["--no-sandbox"])
        tab = browser.new_page(viewport={"width": 678, "height": 1000})      # as wide as the text and its 2 mm on paper
        tab.emulate_media(media="print")
        tab.set_content(text, wait_until="load")
        tab.evaluate("document.fonts.ready")
        wide = tab.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if wide > 0:
            print(f"warning: something is {wide} px wider than the page, so Chromium prints everything smaller")
        tab.pdf(path=str(target), prefer_css_page_size=True, print_background=True, outline=True, tagged=True)
        browser.close()


def once(title: str) -> str:
    """Chromium writes a heading twice into the PDF's outline when it has moved it to the next page."""
    title = re.sub(r"\s+", " ", title).strip()
    half = len(title) // 2
    return title[:half] if title and len(title) % 2 == 0 and title[:half] == title[half:] else title


def tidy_outline(pdf: Path) -> None:
    """The outline a PDF reader shows beside the pages: every heading once, a space after a chapter's number."""
    import logging

    from pypdf import PdfWriter
    from pypdf.generic import NameObject, TextStringObject

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    writer = PdfWriter(clone_from=str(pdf))

    def walk(item: Any) -> None:
        while item is not None:
            item = item.get_object()
            if "/Title" in item:
                item[NameObject("/Title")] = TextStringObject(re.sub(r"^(\d{1,2})(?=[A-Z])", r"\1  ", once(str(item["/Title"]))))
            walk(item.get("/First"))
            item = item.get("/Next")
    walk(writer._root_object.get("/Outlines"))
    writer.add_metadata({"/Title": f"5Dx Editor {version()}: user manual"})
    writer.write(str(pdf))


def page_numbers(pdf: Path, chapters: list[Chapter]) -> dict[str, int]:
    """On which page each chapter and section begins, from the PDF's own outline."""
    from pypdf import PdfReader

    reader = PdfReader(str(pdf))
    found: list[tuple[str, int]] = []

    def walk(items: list) -> None:
        for x in items:
            if isinstance(x, list):
                walk(x)
            else:
                found.append((once(str(x.title)), (reader.get_destination_page_number(x) or 0) + 1))
    walk(reader.outline)
    pages: dict[str, int] = {}
    at = 0
    for c in chapters:
        for key, title in [(c.key, f"{c.number}{c.title}"), *c.sections]:
            want = re.sub(r"\s+", "", html.unescape(title))
            for k in range(at, len(found)):
                if re.sub(r"\s+", "", found[k][0]) == want:
                    pages[key], at = found[k][1], k + 1
                    break
    return pages


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "docs", help="folder for the result")
    parser.add_argument("--html", action="store_true", help="also write the manual as one HTML file")
    parser.add_argument("--no-pdf", action="store_true", help="only the HTML file")
    args = parser.parse_args()
    chapters = [Chapter(p, n) for n, p in enumerate(sorted(CHAPTERS.glob("[0-9]*.md")), 1)]
    bodies = [c.body() for c in chapters]
    whole = "".join(bodies)
    ids = set(re.findall(r'id="([^"]+)"', whole))
    lost = sorted({x for x in re.findall(r'href="#([^"]+)"', whole) if x not in ids})
    if lost:
        raise SystemExit("links that lead nowhere: " + ", ".join(lost))
    args.output.mkdir(parents=True, exist_ok=True)
    pages: dict[str, int] = {}
    if not args.no_pdf:
        target = args.output / f"{NAME}.pdf"
        print_pdf(page(chapters, bodies, {}), target)
        pages = page_numbers(target, chapters)
        print_pdf(page(chapters, bodies, pages), target)              # again, with the page numbers in the contents
        if page_numbers(target, chapters) != pages:
            print("note: the contents have moved a page; run it again", file=sys.stderr)
        tidy_outline(target)
        print(f"{target}  ({target.stat().st_size / 1e6:.1f} MB)")
    if args.html or args.no_pdf:
        target = args.output / f"{NAME}.html"
        target.write_text(page(chapters, bodies, {}), encoding="utf-8")
        print(f"{target}  ({target.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
