"""Questions, messages and the file dialog in the window's look (offscreen)."""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QFileInfo, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QLineEdit,
    QToolButton,
    QTreeView,
)

from fivedx_studio.gui import boxes, files, theme  # noqa: E402
from fivedx_studio.gui.boxes import Box  # noqa: E402

CHOOSE = Box.choose                         # (the tests' own guard replaces it for each test: conftest.py)
KINDS = "Video or project (*.mp4 *.mov *.5dx);;All files (*)"


@pytest.fixture(scope="module")
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app                              # type: ignore[return-value]


@pytest.fixture
def real(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(boxes.Box, "choose", staticmethod(CHOOSE))


def answer(app: QApplication, act: Callable[[Box], object]) -> None:
    """Do something to the box that is about to be shown."""
    def go() -> None:
        box = next((w for w in app.topLevelWidgets() if isinstance(w, Box) and w.isVisible()), None)
        if box is None:
            QTimer.singleShot(20, go)
        else:
            act(box)
    QTimer.singleShot(0, go)


def test_a_question_says_what_its_buttons_do(app: QApplication, real: None) -> None:
    seen: list[tuple[list[str], str]] = []

    def press(key: str) -> Callable[[Box], object]:
        def go(box: Box) -> None:
            seen.append(([b.text() for b in box.buttons.values()], next(b.text() for b in box.buttons.values() if b.isDefault())))
            box.buttons[key].click()
        return go

    answer(app, press("yes"))
    assert Box.ask(None, "Suggest effects again", "Replace what is on fog?", "Replace") is True
    answer(app, press(""))
    assert Box.ask(None, "Remove video 2?", "The theatre forgets it.", "Remove", True) is False
    answer(app, press("discard"))
    assert Box.unsaved(None, "This programme") == "discard"
    # Enter does what is usual - and never what cannot be undone
    assert seen == [(["Cancel", "Replace"], "Replace"), (["Cancel", "Remove"], "Cancel"), (["Cancel", "Don't save", "Save"], "Save")]
    answer(app, lambda box: QTest.keyClick(box, Qt.Key.Key_Escape))
    assert Box.unsaved(None, "This programme") == ""
    answer(app, lambda box: QTest.keyClick(box.buttons["ok"], Qt.Key.Key_Return))
    Box.tell(None, "That did not work", "Why.\n" + "A long line of an error message that has to be broken. " * 6)


def test_a_question_for_a_word_or_a_number(app: QApplication, real: None) -> None:
    def type_word(box: Box) -> None:
        field = box.findChild(QLineEdit)
        assert (field.text() == "fog2" and field.hasFocus()) or not box.isActiveWindow()
        field.setText(" confetti ")
        box.buttons["ok"].click()

    answer(app, type_word)
    assert Box.text(None, "An effect of your own", "Its name", "fog2") == "confetti"
    answer(app, lambda box: box.reject())
    assert Box.text(None, "An effect of your own", "Its name") is None

    def type_number(box: Box) -> None:
        box.findChild(QDoubleSpinBox).setValue(900)
        box.buttons["ok"].click()

    answer(app, type_number)
    assert Box.number(None, "Scale the lane", "In percent", 100, 0, 400, " %") == 400


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(files, "_last", "")
    (tmp_path / "Old films").mkdir()
    for name in ("ride.mp4", "ride.5dx", "notes.txt"):
        (tmp_path / name).write_bytes(b"x")
    return tmp_path


def until(app: QApplication, done: Callable[[], bool], seconds: float = 6.0) -> None:
    end = time.monotonic() + seconds
    while not done() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert done()


def test_the_file_dialog_shows_the_kinds_asked_for(app: QApplication, folder: Path) -> None:
    d = files.FileDialog(None, "Open", str(folder), KINDS)
    d.show()
    tree = d.findChild(QTreeView, "treeView")
    until(app, lambda: tree.model().rowCount(tree.rootIndex()) == 3)
    names = {tree.model().index(r, 0, tree.rootIndex()).data() for r in range(3)}
    assert names == {"Old films", "ride.mp4", "ride.5dx"} and tree.isColumnHidden(2)          # not notes.txt
    d.findChild(QLineEdit, "fileNameEdit").setText("ride.5dx")
    assert Path(d.selectedFiles()[0]) == folder / "ride.5dx"
    d.close()
    d = files.FileDialog(None, "Open", str(folder / "ride.mp4"), KINDS)            # a file: its folder, and the file is chosen
    d.show()
    until(app, lambda: bool(d.selectedFiles()) and Path(d.selectedFiles()[0]) == folder / "ride.mp4")
    ok = next(b for b in d.findChild(QDialogButtonBox).buttons() if b.objectName() == "primary")
    assert ok.text() == "Open" and ok.icon().isNull()
    assert not d.findChild(QToolButton, "newFolderButton").icon().isNull() and d.findChild(QToolButton, "listModeButton").isHidden()
    urls = [Path(u.toLocalFile()) for u in d.sidebarUrls()]
    assert Path.home() in urls and Path("/") in urls and len(set(urls)) == len(urls)
    d.close()


def test_saving_adds_the_ending_and_a_folder_is_a_folder(app: QApplication, folder: Path) -> None:
    assert files._suffix("Motion (*.motion)") == "motion" and files._suffix("Effects (*.fx.json);;All files (*)") == "fx.json"
    assert files._suffix(KINDS) == "" and files._suffix("All files (*)") == ""
    d = files.FileDialog(None, "Export", str(folder / "ride.motion"), "Motion (*.motion)", save=True)
    d.setDefaultSuffix("motion")
    assert Path(d.selectedFiles()[0]) == folder / "ride.motion"
    d.findChild(QLineEdit, "fileNameEdit").setText("second try")
    assert Path(d.selectedFiles()[0]) == folder / "second try.motion"
    d.deleteLater()
    d = files.FileDialog(None, "Your folder", str(folder), folder=True)
    assert d.findChild(QComboBox, "fileTypeCombo").isHidden() and Path(d.selectedFiles()[0]) == folder
    d.deleteLater()


@pytest.mark.skipif(files.own_dialog(), reason="the system's own dialog")
def test_the_next_dialog_begins_where_the_last_one_ended(app: QApplication, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def pick(self: files.FileDialog) -> int:
        self.selectFile("ride.mp4")
        return int(files.FileDialog.DialogCode.Accepted.value)

    monkeypatch.setattr(files.FileDialog, "exec", pick)
    assert Path(files.open_file(None, "Open", str(folder), KINDS)) == folder / "ride.mp4"
    assert files.first_folder() == str(folder) and files.first_folder("/x") == "/x"
    monkeypatch.setattr(files.FileDialog, "exec", lambda self: int(files.FileDialog.DialogCode.Rejected.value))
    assert files.open_file(None, "Open", "", KINDS) == "" and files.save_file(None, "Save", "a.txt", "Text (*.txt)") == ""
    assert files.open_files(None, "Open", "", KINDS) == [] and files.choose_folder(None, "Folder") == ""


def test_every_kind_of_file_has_its_sign(app: QApplication, folder: Path) -> None:
    signs = files.Signs()
    for path in (folder, folder / "ride.mp4", folder / "ride.5dx", folder / "notes.txt", folder / "none.xyz", Path("/"), Path.home()):
        assert not signs.icon(QFileInfo(str(path))).isNull()
    for kind in files.QAbstractFileIconProvider.IconType:
        assert not signs.icon(kind).isNull()
