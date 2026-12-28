"""Questions and messages in the window's own look: a sign, a few words, buttons that say what they do.

    Box.ask(self, "Remove the video", "Remove video 2 from the theatre?", "Remove", danger=True)   -> bool
    Box.tell(self, "Not saved", "…", kind="bad")
    Box.unsaved(self, "This venue patch")                                                          -> "save", "discard" or ""
    Box.choose(self, title, text, (("", "Cancel", ""), ("new", "Make it again", ""), ("open", "Open it", "primary")))
    Box.text(self, title, text, value)   Box.number(self, title, text, value, low, high, " %")     -> what was typed, or None

All of them go through ``choose``: a test answers there.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QLayout, QLineEdit, QPushButton, QWidget

from .. import PRODUCT_TITLE
from . import theme
from .widgets import Sign, button, hrow, label, vbox

SIGNS = {"ask": ("circle-question-mark", "ACCENT"), "info": ("info", "ACCENT"), "good": ("circle-check", "SUCCESS"),
         "warn": ("triangle-alert", "ATTENTION"), "bad": ("circle-alert", "DANGER")}
Answer = tuple[str, str, str]               # what it returns, what the button says, how it looks ("primary", "danger", "")


class Box(QDialog):
    def __init__(self, parent: QWidget | None, title: str, text: str, buttons: Sequence[Answer], kind: str = "ask",
                 field: QWidget | None = None) -> None:
        super().__init__(parent)
        self.answer = ""
        self.setWindowTitle(PRODUCT_TITLE)
        self.setAccessibleName(title)
        self.setAccessibleDescription(text)
        name, role = SIGNS[kind]
        heading = label(title, "title", wrap=True)
        words = label(text, wrap=True)
        words.setTextFormat(Qt.TextFormat.PlainText)
        words.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        words.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        said = vbox(heading, words, spacing=8)
        if field is not None:
            said.addSpacing(theme.px(6))
            said.addWidget(field)
        self.buttons: dict[str, QPushButton] = {}
        row = hrow(None, spacing=10)
        for key, shown, look in buttons:
            b = button(shown, lambda k=key: self._end(k), role=look)
            b.setMinimumWidth(theme.px(88))
            b.setAutoDefault(look != "danger")               # Enter never does what cannot be undone
            self.buttons[key] = b
            row.addWidget(b)
        first = next((k for k, _t, look in buttons if look == "primary"), "" if "" in self.buttons else buttons[-1][0])
        self.buttons[first].setDefault(True)
        whole = vbox(hrow(vbox(Sign(name, role, size=26), None), 6, said), 14, row, margins=(24, 22, 24, 20))
        whole.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.setLayout(whole)
        # as wide as reads well: a short question stays small, a long text does not become a tower
        longest = max((words.fontMetrics().horizontalAdvance(x) for x in text.split("\n")), default=0)
        words.setFixedWidth(max(theme.px(280), min(longest + theme.px(6), theme.px(520))))
        heading.setFixedWidth(words.width())
        theme.adopt(self)
        (field if field is not None else self.buttons[first]).setFocus()

    def _end(self, key: str) -> None:
        self.answer = key
        self.accept()

    def reject(self) -> None:
        self.answer = ""
        super().reject()

    # ------------------------------------------------------------------ to use
    @staticmethod
    def choose(parent: QWidget | None, title: str, text: str, buttons: Sequence[Answer], kind: str = "ask",
               field: QWidget | None = None) -> str:
        """Shows it and waits for the answer: the button's own word; "" for Escape."""
        box = Box(parent, title, text, buttons, kind, field)
        if QGuiApplication.overrideCursor() is not None:
            QGuiApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
            box.finished.connect(lambda _r: QGuiApplication.restoreOverrideCursor())
        box.exec()
        answer = box.answer
        box.deleteLater()
        return answer

    @staticmethod
    def ask(parent: QWidget | None, title: str, text: str, yes: str = "Yes", danger: bool = False, no: str = "Cancel") -> bool:
        return Box.choose(parent, title, text, (("", no, ""), ("yes", yes, "danger" if danger else "primary")),
                          "warn" if danger else "ask") == "yes"

    @staticmethod
    def tell(parent: QWidget | None, title: str, text: str, kind: str = "bad") -> None:
        Box.choose(parent, title, text, (("ok", "OK", "primary"),), kind)

    @staticmethod
    def unsaved(parent: QWidget | None, what: str) -> str:
        return Box.choose(parent, "Unsaved changes", f"{what} has changes that are not saved.",
                          (("", "Cancel", ""), ("discard", "Don't save", "danger"), ("save", "Save", "primary")), "ask")

    @staticmethod
    def text(parent: QWidget | None, title: str, text: str, value: str = "", ok: str = "OK") -> str | None:
        field = QLineEdit(value)
        field.setAccessibleName(title)
        field.selectAll()
        done = Box.choose(parent, title, text, (("", "Cancel", ""), ("ok", ok, "primary")), "ask", field) == "ok"
        return field.text().strip() if done else None

    @staticmethod
    def number(parent: QWidget | None, title: str, text: str, value: float, low: float, high: float, unit: str = "", ok: str = "OK") -> float | None:
        field = QDoubleSpinBox()
        field.setDecimals(0)
        field.setRange(low, high)
        field.setSuffix(unit)
        field.setValue(value)
        field.setAccessibleName(title)
        field.selectAll()
        done = Box.choose(parent, title, text, (("", "Cancel", ""), ("ok", ok, "primary")), "ask", field) == "ok"
        return field.value() if done else None
