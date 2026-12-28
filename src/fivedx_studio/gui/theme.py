"""Look of the Editor: quiet graphite surfaces (or light ones), one accent colour, Inter for words and JetBrains
Mono for time codes, numbers in columns and code. Both fonts are bundled (SIL Open Font License).

One place for every colour, so the style sheet and what the program paints itself (timeline, platform,
plots, block editor) cannot drift apart. ``use`` changes the scheme, the accent or the size while the
program runs: read the colours as ``theme.FG`` when you paint, do not keep them.
"""

from __future__ import annotations

from pathlib import Path

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QAbstractButton, QApplication, QLayout, QWidget

SCHEMES: dict[str, dict[str, str]] = {
    "dark": {
        "INSET": "#0b0d12", "CANVAS": "#11141a", "SUBTLE": "#191d25", "OVERLAY": "#21262f", "RAISED": "#272d38", "HOVER": "#303846",
        "BORDER": "#353d4b", "BORDER_MUTED": "#242a35", "FG": "#eceff4", "FG_MUTED": "#a4adbc", "FG_SUBTLE": "#717b8c",
        "SUCCESS": "#4fce8a", "SUCCESS_EMPHASIS": "#23875a", "ATTENTION": "#f7b04a", "DANGER": "#ff6b6f", "DANGER_EMPHASIS": "#d9363e",
        "DONE": "#a99bff", "PINK": "#f77fb4", "CYAN": "#4ccfdf", "AXIS_1": "#6aa7ff", "AXIS_2": "#4fce8a", "AXIS_3": "#f7b04a",
    },
    "light": {
        "INSET": "#e8ebf0", "CANVAS": "#f3f5f8", "SUBTLE": "#ffffff", "OVERLAY": "#ffffff", "RAISED": "#e6e9ef", "HOVER": "#d9dee7",
        "BORDER": "#c6cdd8", "BORDER_MUTED": "#dde2ea", "FG": "#171a21", "FG_MUTED": "#525c6b", "FG_SUBTLE": "#7d8796",
        "SUCCESS": "#137a47", "SUCCESS_EMPHASIS": "#137a47", "ATTENTION": "#a15c00", "DANGER": "#cb2431", "DANGER_EMPHASIS": "#cb2431",
        "DONE": "#6750d8", "PINK": "#bf3a7c", "CYAN": "#0b7b8a", "AXIS_1": "#2a66d4", "AXIS_2": "#137a47", "AXIS_3": "#a86200",
    },
}
# accent: (dark: for text and lines, filled; light: for text and lines, filled; the text on the filled colour in both)
ACCENTS: dict[str, tuple[str, str, str, str, str, str]] = {
    "Aqua": ("#45d0e4", "#22b8ce", "#0b7b8a", "#0b7b8a", "#041418", "#ffffff"),
    "Iris": ("#94a1ff", "#6474f5", "#4a59d9", "#4a59d9", "#ffffff", "#ffffff"),
    "Coral": ("#ff9075", "#f2674a", "#c4401f", "#c4401f", "#1d0701", "#ffffff"),
    "Gold": ("#f5c451", "#e5ad24", "#8a6200", "#8a6200", "#1a1200", "#ffffff"),
    "Leaf": ("#7fd98f", "#48b562", "#1d7a35", "#1d7a35", "#04140a", "#ffffff"),
}
DEFAULT_ACCENT = "Aqua"
SCALES = (0.9, 1.0, 1.1, 1.25, 1.5)

# the colours in use (set by `use`)
SCHEME = "dark"
ACCENT_NAME = DEFAULT_ACCENT
SCALE = 1.0
INSET = CANVAS = SUBTLE = OVERLAY = RAISED = HOVER = BORDER = BORDER_MUTED = FG = FG_MUTED = FG_SUBTLE = ""
SUCCESS = SUCCESS_EMPHASIS = ATTENTION = DANGER = DANGER_EMPHASIS = DONE = PINK = CYAN = ACCENT = ACCENT_EMPHASIS = ON_ACCENT = ""
AXIS_COLOURS: tuple[str, str, str] = ("", "", "")     # surge/sway/heave and roll/pitch/yaw
PICTURE = "#06070a"                                   # behind a video: dark in every scheme

FONT_FAMILY = "Inter"
MONO_FAMILY = "JetBrains Mono"
FONT_DIR = Path(__file__).resolve().parent / "fonts"
_families: set[str] | None = None


def use(scheme: str = "dark", accent: str = DEFAULT_ACCENT, scale: float = 1.0) -> None:
    """Choose the colours and the size for everything that is painted from now on."""
    global SCHEME, ACCENT_NAME, SCALE, AXIS_COLOURS
    SCHEME = scheme if scheme in SCHEMES else "dark"
    ACCENT_NAME = accent if accent in ACCENTS else DEFAULT_ACCENT
    SCALE = min(max(float(scale), 0.75), 2.0)
    colours = SCHEMES[SCHEME]
    globals().update({k: v for k, v in colours.items() if not k.startswith("AXIS_")})
    dark = SCHEME == "dark"
    line, fill, line_light, fill_light, on, on_light = ACCENTS[ACCENT_NAME]
    globals().update(ACCENT=line if dark else line_light, ACCENT_EMPHASIS=fill if dark else fill_light, ON_ACCENT=on if dark else on_light)
    AXIS_COLOURS = (colours["AXIS_1"], colours["AXIS_2"], colours["AXIS_3"])


use()


def px(n: float) -> int:
    """A length for the chosen size."""
    return round(n * SCALE)


def load_fonts() -> set[str]:
    """Register the bundled fonts; returns the families there are."""
    global _families
    if _families is None:
        _families = set()
        for ttf in sorted(FONT_DIR.glob("*.ttf")):
            font_id = QFontDatabase.addApplicationFont(str(ttf))
            if font_id >= 0:
                _families.update(QFontDatabase.applicationFontFamilies(font_id))
    return _families


def adopt(root: QWidget) -> None:
    """Give every child widget and layout of `root` that Python still owns to its Qt parent.

    PySide leaves a widget with Python when it is put into a layout that has no parent widget yet (a
    row that is filled first and added to the window afterwards). Such a widget then has two owners:
    its window in Qt, and Python. At the end of the program PySide destroys what Python owns, in no
    particular order - and a window that goes before widgets Python believes it owns has ended in a
    crash at exit. Call this once a window is built."""
    for kind in (QWidget, QLayout):
        for child in root.findChildren(kind):      # PySide hands what a parent returns as its child over to that parent
            if shiboken6.ownedByPython(child) and child.parent() is not None:
                child.setParent(child.parent())    # the same parent again: nothing moves, the ownership does
    for button in root.findChildren(QAbstractButton):      # the ring of the focus is for the keyboard, not for a click
        if button.focusPolicy() == Qt.FocusPolicy.StrongFocus:
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)


def dispose(*windows: QWidget | None) -> None:
    """Destroy windows now and in this order, instead of leaving them to the end of the program."""
    for window in windows:
        if window is not None and shiboken6.isValid(window):
            shiboken6.delete(window)


def font(size: float = 10.0, bold: bool = False, medium: bool = False) -> QFont:
    """The text font, its digits all of one width. ``size`` in points, for the chosen size of everything."""
    f = QFont(FONT_FAMILY if FONT_FAMILY in load_fonts() else "sans-serif")
    f.setStyleHint(QFont.StyleHint.SansSerif)
    f.setPointSizeF(size * SCALE)
    f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Medium if medium else QFont.Weight.Normal)
    f.setFeature(QFont.Tag("tnum"), 1)
    return f


def mono(size: float = 10.0, bold: bool = False, medium: bool = False) -> QFont:
    """The font for time codes, code and what programs print."""
    f = QFont(MONO_FAMILY if MONO_FAMILY in load_fonts() else "monospace")
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setPointSizeF(size * SCALE)
    f.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Medium if medium else QFont.Weight.Normal)
    return f


def colour(hex_code: str, alpha: int = 255) -> QColor:
    c = QColor(hex_code)
    c.setAlpha(alpha)
    return c


def ink(hex_code: str) -> str:
    """An effect's own colour, brought to where it can be read on the surfaces of the scheme."""
    c = QColor(hex_code)
    h, s, light = c.hslHueF(), c.hslSaturationF(), c.lightnessF()
    if SCHEME == "light" and light > 0.43:
        c.setHslF(max(h, 0.0), s, 0.40)
    elif SCHEME == "dark" and light < 0.55:
        c.setHslF(max(h, 0.0), s, 0.62)
    return c.name()


def of(name: str) -> str:
    """The colour of the moment by its name here ("ACCENT", "AXIS_1"); an effect's own colour as it can be read."""
    if name.startswith("#"):
        return ink(name)
    if name.startswith("AXIS_"):
        return AXIS_COLOURS[int(name[5:]) - 1]
    return str(globals()[name])


def rgba(hex_code: str, alpha: float) -> str:
    """A colour for the style sheet, partly transparent (alpha 0-1)."""
    c = QColor(hex_code)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:g})"


def style() -> str:
    """The style sheet for the colours and the size in use."""
    dark = SCHEME == "dark"
    field = INSET if dark else "#ffffff"
    images = (Path(__file__).resolve().parent / "icons").as_posix()
    tick = f"{images}/check-{'light' if QColor(ON_ACCENT).lightness() > 128 else 'dark'}.png"
    tint = rgba(ACCENT, 0.16 if dark else 0.13)
    # (corners rounder than half the height are not rounded at all: these are worked out for every size)
    knob = px(4) + 2 * px(5)                          # a slider's handle, as wide as it is high
    bar_round = (px(10) - 2 * px(2)) // 2             # a scroll bar's handle
    return f"""
* {{ outline: none; }}
QWidget {{ color: {FG}; font-family: "{FONT_FAMILY}", sans-serif; font-size: {px(13)}px; }}
QMainWindow, QDialog, QWidget#page, QWidget#window {{ background: {CANVAS}; }}
QToolTip {{ background: {OVERLAY}; color: {FG}; border: 1px solid {BORDER}; padding: {px(6)}px {px(8)}px; }}

QMenuBar {{ background: {CANVAS}; border-bottom: 1px solid {BORDER_MUTED}; padding: {px(3)}px {px(6)}px; }}
QMenuBar::item {{ background: transparent; padding: {px(5)}px {px(10)}px; border-radius: {px(6)}px; }}
QMenuBar::item:selected {{ background: {RAISED}; }}
QMenu {{ background: {OVERLAY}; border: 1px solid {BORDER}; border-radius: {px(10)}px; padding: {px(6)}px; }}
QMenu::item {{ padding: {px(7)}px {px(26)}px {px(7)}px {px(12)}px; border-radius: {px(6)}px; }}
QMenu::item:selected {{ background: {tint}; color: {FG}; }}
QMenu::item:disabled {{ color: {FG_SUBTLE}; }}
QMenu::icon {{ padding-left: {px(8)}px; }}
QMenu::separator {{ height: 1px; background: {BORDER_MUTED}; margin: {px(6)}px {px(8)}px; }}
QMenu::right-arrow {{ width: {px(8)}px; }}

QPushButton, QToolButton {{ background: {RAISED}; border: 1px solid transparent; border-radius: {px(8)}px; padding: {px(6)}px {px(13)}px;
    color: {FG}; font-weight: 500; }}
QPushButton:hover, QToolButton:hover {{ background: {HOVER}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {BORDER}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {FG_SUBTLE}; background: {BORDER_MUTED}; }}
QPushButton:checked, QToolButton:checked {{ background: {tint}; color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT_EMPHASIS}; color: {ON_ACCENT}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT}; color: {ON_ACCENT}; }}
QPushButton#primary:disabled {{ background: {rgba(ACCENT_EMPHASIS, 0.22)}; color: {FG_SUBTLE}; }}
QPushButton#danger {{ color: {DANGER}; }}
QPushButton#danger:hover {{ background: {DANGER_EMPHASIS}; color: #ffffff; }}
QPushButton#danger:disabled {{ color: {FG_SUBTLE}; }}
QPushButton#live:checked {{ background: {DANGER_EMPHASIS}; color: #ffffff; font-weight: 600; }}
QPushButton#tight, QToolButton#tight {{ padding: {px(6)}px {px(6)}px; }}
QPushButton#quiet, QToolButton#quiet {{ background: transparent; color: {ACCENT}; padding: {px(4)}px {px(6)}px; }}
QPushButton#quiet:hover, QToolButton#quiet:hover {{ background: {tint}; }}
QPushButton#quiet:checked {{ background: transparent; }}
QPushButton#quiet:disabled {{ color: {FG_SUBTLE}; background: transparent; }}
QPushButton#plain, QToolButton#plain {{ background: transparent; color: {FG_MUTED}; padding: {px(5)}px {px(7)}px; }}
QPushButton#plain:hover, QToolButton#plain:hover {{ background: {RAISED}; color: {FG}; }}
QPushButton#plain:checked, QToolButton#plain:checked {{ background: {tint}; color: {ACCENT}; }}
QPushButton#plain:disabled, QToolButton#plain:disabled {{ color: {FG_SUBTLE}; background: transparent; }}
QPushButton#tile {{ background: {RAISED}; border-radius: {px(10)}px; padding: {px(8)}px {px(6)}px; text-align: left; }}
QPushButton#tile:hover {{ background: {HOVER}; }}
QPushButton#pill {{ background: transparent; border: 1px solid {BORDER_MUTED}; border-radius: {px(13)}px; padding: {px(5)}px {px(13)}px; color: {FG_MUTED}; }}
QPushButton#pill:hover {{ border-color: {BORDER}; color: {FG}; }}
QPushButton#pill:checked {{ background: {tint}; border-color: transparent; color: {ACCENT}; }}
QPushButton#row {{ background: transparent; border-radius: {px(8)}px; padding: {px(8)}px {px(10)}px; text-align: left; font-weight: 500; }}
QPushButton#row:hover {{ background: {RAISED}; }}
QPushButton#find {{ background: {INSET}; border-color: {BORDER_MUTED}; color: {FG_SUBTLE}; font-weight: 400; padding: {px(6)}px {px(14)}px; }}
QPushButton#find:hover {{ border-color: {BORDER}; color: {FG_MUTED}; }}
QToolButton::menu-indicator {{ image: none; }}
QPushButton::menu-indicator {{ image: url("{images}/arrow.png"); width: {px(12)}px; height: {px(12)}px; subcontrol-position: right center; right: {px(7)}px; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{ background: {field}; border: 1px solid {BORDER_MUTED};
    border-radius: {px(8)}px; padding: {px(5)}px {px(9)}px; selection-background-color: {ACCENT_EMPHASIS}; selection-color: {ON_ACCENT}; }}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: {BORDER}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {ACCENT}; }}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color: {FG_SUBTLE}; background: {SUBTLE}; }}
QLineEdit:read-only {{ color: {FG_MUTED}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0px; border: none; }}
QSpinBox#value, QDoubleSpinBox#value {{ background: transparent; border-color: transparent; padding: {px(2)}px {px(5)}px; color: {FG}; font-weight: 500; }}
QSpinBox#value:hover, QDoubleSpinBox#value:hover {{ background: {field}; border-color: {BORDER_MUTED}; }}
QSpinBox#value:focus, QDoubleSpinBox#value:focus {{ background: {field}; border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: {px(26)}px; }}
QComboBox::down-arrow {{ image: url("{images}/arrow.png"); width: {px(14)}px; height: {px(14)}px; }}
QComboBox QAbstractItemView {{ background: {OVERLAY}; border: 1px solid {BORDER}; border-radius: {px(8)}px; padding: {px(4)}px; selection-background-color: {tint};
    selection-color: {FG}; }}
QCheckBox, QRadioButton {{ spacing: {px(8)}px; }}
QCheckBox::indicator {{ width: {px(16)}px; height: {px(16)}px; border: 1px solid {BORDER}; border-radius: {px(5)}px; background: {field}; }}
QCheckBox::indicator:checked {{ background: {ACCENT_EMPHASIS}; border-color: {ACCENT_EMPHASIS}; image: url("{tick}"); }}
QMenu::indicator {{ width: {px(14)}px; height: {px(14)}px; border: 1px solid {BORDER}; border-radius: {px(4)}px; margin-left: {px(8)}px; }}
QMenu::indicator:checked {{ background: {ACCENT_EMPHASIS}; border-color: {ACCENT_EMPHASIS}; image: url("{tick}"); }}
QCheckBox:disabled {{ color: {FG_SUBTLE}; }}

QTabWidget::pane {{ border: none; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: transparent; color: {FG_MUTED}; padding: {px(8)}px {px(12)}px; border: none; border-bottom: 2px solid transparent; font-weight: 500; }}
QTabBar::tab:hover {{ color: {FG}; }}
QTabBar::tab:selected {{ color: {FG}; border-bottom: 2px solid {ACCENT}; }}

QTableWidget, QTreeWidget, QListWidget {{ background: transparent; border: none; gridline-color: transparent; show-decoration-selected: 0; }}
QTableWidget {{ font-size: {px(12)}px; }}
QTableWidget::item {{ padding: {px(3)}px {px(7)}px; border-bottom: 1px solid {BORDER_MUTED}; }}
QTableWidget::item:selected {{ background: {tint}; color: {FG}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {FG_SUBTLE}; padding: {px(5)}px {px(8)}px; border: none; border-bottom: 1px solid {BORDER_MUTED};
    font-size: {px(11)}px; font-weight: 500; }}
QTableCornerButton::section {{ background: transparent; border: none; }}
QTreeWidget::item, QListWidget::item {{ padding: {px(5)}px {px(8)}px; border-radius: {px(6)}px; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {RAISED if dark else INSET}; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {tint}; color: {FG}; }}
QTreeWidget::branch, QTreeWidget::branch:selected, QTreeWidget::branch:hover {{ background: transparent; }}

QFileDialog QTreeView, QFileDialog QListView {{ background: {SUBTLE}; border: none; border-radius: {px(10)}px; padding: {px(6)}px; show-decoration-selected: 1;
    alternate-background-color: transparent; }}
QFileDialog QTreeView::item, QFileDialog QListView::item {{ height: {px(30)}px; padding: 0 {px(6)}px; border: none; }}
QFileDialog QTreeView::item:hover, QFileDialog QListView::item:hover {{ background: {RAISED if dark else INSET}; }}
QFileDialog QTreeView::item:selected, QFileDialog QListView::item:selected {{ background: {tint}; color: {FG}; }}
QFileDialog QTreeView::branch {{ background: transparent; }}
QFileDialog QToolButton {{ background: transparent; padding: {px(6)}px; }}
QFileDialog QToolButton:hover {{ background: {RAISED}; }}
QFileDialog QToolButton:disabled {{ background: transparent; }}
QDialogButtonBox {{ dialogbuttonbox-buttons-have-icons: 0; }}

QAbstractScrollArea::corner {{ background: transparent; border: none; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: {px(10)}px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: {px(10)}px; margin: 0; }}
QScrollBar::handle {{ background: {BORDER}; border-radius: {bar_round}px; min-width: {px(28)}px; min-height: {px(28)}px; margin: {px(2)}px; }}
QScrollBar::handle:hover {{ background: {FG_SUBTLE}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; border: none; width: 0; height: 0; }}

QSplitter::handle {{ background: transparent; }}
QSplitter::handle:horizontal {{ width: {px(8)}px; }}
QSplitter::handle:vertical {{ height: {px(8)}px; }}
QSplitter::handle:hover {{ background: {rgba(ACCENT, 0.25)}; border-radius: {px(3)}px; }}

QProgressBar {{ background: {BORDER_MUTED}; border: none; border-radius: {px(6) // 2}px; text-align: center; color: {FG_MUTED}; max-height: {px(6)}px; }}
QProgressBar::chunk {{ background: {ACCENT_EMPHASIS}; border-radius: {px(6) // 2}px; }}
QSlider:horizontal {{ min-height: {knob + 2}px; }}
QSlider::groove:horizontal {{ height: {px(4)}px; background: {BORDER if dark else HOVER}; border-radius: {px(2)}px; }}
QSlider::sub-page:horizontal {{ background: {rgba(ACCENT_EMPHASIS, 0.85)}; border-radius: {px(2)}px; }}
QSlider#centred::sub-page:horizontal {{ background: {BORDER if dark else HOVER}; }}
QSlider::handle:horizontal {{ width: {knob - 2}px; margin: -{px(5)}px 0; border-radius: {knob // 2}px; background: {FG if dark else "#ffffff"};
    border: 1px solid {CANVAS if dark else FG_SUBTLE}; }}
QSlider::handle:horizontal:hover {{ background: {ACCENT}; }}
QSlider::handle:horizontal:disabled {{ background: {FG_SUBTLE}; }}
QSlider::sub-page:horizontal:disabled {{ background: {BORDER}; }}
QGroupBox {{ background: {SUBTLE}; border: none; border-radius: {px(12)}px; margin: 0; padding: {px(36)}px {px(8)}px {px(6)}px {px(8)}px; }}
QGroupBox::title {{ subcontrol-origin: padding; subcontrol-position: top left; left: {px(14)}px; top: {px(11)}px; color: {FG}; font-weight: 600; }}

QFrame#card, QWidget#card {{ background: {SUBTLE}; border-radius: {px(12)}px; }}
QFrame#sunken {{ background: {INSET}; border-radius: {px(12)}px; }}
QFrame#picture {{ background: {PICTURE}; border-radius: {px(12)}px; }}
QFrame#bar {{ background: {CANVAS}; }}
QFrame#topbar {{ background: {CANVAS}; border-bottom: 1px solid {BORDER_MUTED}; }}
QFrame#rail {{ background: {CANVAS}; border-right: 1px solid {BORDER_MUTED}; }}
QFrame#footer {{ background: {CANVAS}; border-top: 1px solid {BORDER_MUTED}; }}
QFrame#panel {{ background: {SUBTLE}; border-radius: {px(12)}px; }}
QFrame#popup {{ background: {OVERLAY}; border: 1px solid {BORDER}; border-radius: {px(14)}px; }}
QFrame#line {{ background: {BORDER_MUTED}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#alert {{ background: {rgba(DANGER, 0.13)}; border: 1px solid {rgba(DANGER, 0.4)}; border-radius: {px(10)}px; }}
QFrame#warn {{ background: {rgba(ATTENTION, 0.12)}; border: 1px solid {rgba(ATTENTION, 0.35)}; border-radius: {px(10)}px; }}
QFrame#invite {{ background: {rgba(ACCENT, 0.10)}; border: 1px solid {rgba(ACCENT, 0.45)}; border-radius: {px(12)}px; }}
QLabel#digits {{ font-family: "{MONO_FAMILY}"; font-size: {px(22)}px; font-weight: 600; color: {ACCENT}; }}

QLabel {{ background: transparent; }}
QLabel#muted {{ color: {FG_MUTED}; }}
QLabel#subtle {{ color: {FG_SUBTLE}; }}
QLabel#display {{ font-size: {px(26)}px; font-weight: 600; }}
QLabel#title {{ font-size: {px(18)}px; font-weight: 600; }}
QLabel#heading {{ font-size: {px(13)}px; font-weight: 600; }}
QLabel#hint {{ color: {FG_SUBTLE}; font-size: {px(12)}px; }}
QLabel#small {{ color: {FG_MUTED}; font-size: {px(12)}px; }}
QLabel#note {{ background: {tint}; border-radius: {px(8)}px; padding: {px(9)}px {px(12)}px; }}
QLabel#warning {{ color: {ATTENTION}; }}
QLabel#danger {{ color: {DANGER}; }}
QLabel#ok {{ color: {SUCCESS}; }}
QLabel#badge {{ background: {RAISED}; border-radius: {px(10)}px; padding: {px(2)}px {px(9)}px; color: {FG_MUTED}; font-size: {px(12)}px; }}
QLabel#key {{ background: {RAISED}; border-radius: {px(5)}px; padding: {px(2)}px {px(8)}px; font-size: {px(12)}px; font-weight: 500; }}
QPushButton#link {{ background: transparent; border: none; padding: 0; text-align: left; font-weight: 600; }}
QPushButton#link:hover {{ color: {ACCENT}; }}
QLabel#code, QLineEdit#code {{ font-family: "{MONO_FAMILY}", monospace; font-size: {px(12)}px; }}
QLabel#time {{ font-family: "{MONO_FAMILY}", monospace; font-size: {px(14)}px; font-weight: 500; }}
QPlainTextEdit#bare {{ background: transparent; border: none; padding: 0; font-size: {px(12)}px; color: {FG_MUTED}; }}
QGraphicsView {{ border: none; border-radius: {px(8)}px; background: {INSET}; }}
QPlainTextEdit#sheet {{ font-family: "{MONO_FAMILY}", monospace; font-size: {px(13)}px; }}
QPlainTextEdit#code {{ font-family: "{MONO_FAMILY}", monospace; font-size: {px(12)}px; }}
"""


STYLE = style()                                       # (as it was at the start; `apply` makes it anew)


def apply(app: QApplication, scheme: str | None = None, accent: str | None = None, scale: float | None = None) -> None:
    """Fonts, palette and style sheet for the whole application; with arguments, in another scheme, accent or size."""
    if scheme is not None or accent is not None or scale is not None:
        use(scheme or SCHEME, accent or ACCENT_NAME, scale or SCALE)
    load_fonts()
    app.setStyle("Fusion")
    app.setFont(font(9.75))
    pal = QPalette()
    for role, value in (
        (QPalette.ColorRole.Window, CANVAS), (QPalette.ColorRole.Base, CANVAS), (QPalette.ColorRole.AlternateBase, SUBTLE),
        (QPalette.ColorRole.WindowText, FG), (QPalette.ColorRole.Text, FG), (QPalette.ColorRole.ButtonText, FG),
        (QPalette.ColorRole.Button, RAISED), (QPalette.ColorRole.Highlight, ACCENT_EMPHASIS),
        (QPalette.ColorRole.HighlightedText, ON_ACCENT), (QPalette.ColorRole.ToolTipBase, OVERLAY),
        (QPalette.ColorRole.ToolTipText, FG), (QPalette.ColorRole.PlaceholderText, FG_SUBTLE), (QPalette.ColorRole.Link, ACCENT),
    ):
        pal.setColor(role, QColor(value))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(FG_SUBTLE))
    app.setPalette(pal)
    app.setStyleSheet(style())
