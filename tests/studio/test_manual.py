"""The manual (docs/manual) keeps up with the program: every page, menu entry and function is in it, and nothing it points at is missing."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fivedx_studio import commands

ROOT = Path(__file__).resolve().parents[2]
MANUAL = ROOT / "docs" / "manual"
CHAPTERS = {p.name: p.read_text(encoding="utf-8") for p in sorted(MANUAL.glob("[0-9]*.md"))}
REFERENCE = CHAPTERS["28-reference.md"]


def _anchor(heading: str) -> str:
    """The name GitHub (and pandoc) give a heading."""
    words = re.sub(r"[`*]|\[([^\]]*)\]\([^)]*\)", lambda m: m[1] or "", heading).strip().lower()
    return "".join(c for c in words if c in " -_" or unicodedata.category(c)[0] in "LN").replace(" ", "-")


def _without_code(text: str) -> str:
    return re.sub(r"```.*?```|`[^`\n]*`", "", text, flags=re.S)


def test_every_chapter_begins_with_its_heading_and_they_are_in_order() -> None:
    assert len(CHAPTERS) == 28 and [int(n[:2]) for n in CHAPTERS] == list(range(1, 29))
    for name, text in CHAPTERS.items():
        assert text.startswith("# "), name


def test_links_and_pictures_lead_somewhere() -> None:
    anchors = {name: {_anchor(h) for h in re.findall(r"^#{1,4} (.+)$", text, re.M)} for name, text in CHAPTERS.items()}
    lost, used = [], set()
    for name, text in CHAPTERS.items():
        for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text) + re.findall(r"<!-- (?:svg|code): (\S+) -->", text):
            used.add(target)
            if not (MANUAL / target).is_file():
                lost.append(f"{name}: {target}")
        for target in re.findall(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", _without_code(text)):
            if target.startswith(("http://", "https://")):
                continue
            page, _, anchor = target.partition("#")
            page = page or name
            if not anchor and (MANUAL / page).is_file():
                continue
            if page not in CHAPTERS or (anchor and anchor not in anchors[page]):
                lost.append(f"{name}: {target}")
    assert not lost
    pictures = {p.relative_to(MANUAL).as_posix() for p in (MANUAL / "images").iterdir()} - {"images/cover.jpg"}
    assert not pictures - used, "pictures nobody sees"


def test_every_function_is_in_the_reference() -> None:
    missing = [c.title for c in commands.every() if f"`5dx {' '.join(c.id)}`" not in REFERENCE]
    assert not missing


def test_every_page_and_menu_entry_is_named() -> None:
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtWidgets import QApplication

    from fivedx_studio.gui import theme
    from fivedx_studio.gui.main_window import StudioWindow
    from fivedx_studio.gui.shell import PLACES

    whole = "\n".join(CHAPTERS.values())
    assert not [p.text for p in PLACES.values() if not re.search(rf"(?:\*|▸ |\[|\| |# ){re.escape(p.text)}", whole)]
    app = QApplication.instance() or QApplication([])
    win = StudioWindow()
    try:
        parts = {p.title for p in commands.PARTS}
        plain = re.sub(r"\s+", " ", REFERENCE.lower().replace("…", ""))
        missing = []
        for top in win.menuBar().actions():
            name = top.text().replace("&", "")
            assert f"### {name}\n" in REFERENCE, name
            for entry in top.menu().actions():
                text = re.sub(r"\s*\([^)]*\)$", "", entry.text().replace("&", "").replace("…", "")).strip()
                short = text.partition(": ")[2] or text                        # ("Live show: its settings": the row may name several)
                if text and text not in parts and text.lower() not in plain and short.lower() not in plain:
                    missing.append(f"{name} ▸ {entry.text()}")
        assert not missing, "\n".join(missing)
    finally:
        win.dirty = False
        win.close()
        theme.dispose(win)
        app.processEvents()


def test_the_files_to_install_have_todays_versions() -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    player = ROOT / "player" / "VERSION"                                # (in the repository; the Editor's own archive has it too)
    of_player = player.read_text(encoding="utf-8").strip() if player.is_file() else ""
    for name, text in CHAPTERS.items():
        for found in re.findall(r"5dx-editor_(\d+\.\d+\.\d+)|5Dx-Editor-(\d+\.\d+\.\d+)", text):
            assert (found[0] or found[1]) == version, name
        for found in re.findall(r"5Dx-Player-(\d+\.\d+\.\d+)", text):
            assert not of_player or found == of_player, name
