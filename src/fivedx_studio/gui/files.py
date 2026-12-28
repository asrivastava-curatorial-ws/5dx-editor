"""Choosing files and folders.

    open_file(self, "Open a video", "", "Video (*.mp4 *.mov)")   -> the path, or "" for none
    open_files(…)   save_file(…)   choose_folder(…)

Windows and macOS show their own dialog. On Linux, Qt can only show the desktop's own when it was built together
with it, which the Qt of this program is not: there, Qt's plain dialog is dressed like the window - its signs, the
folders one goes to (videos, downloads, your 5Dx folder, other disks), and what each kind of file is.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QDir, QFileInfo, QSize, QStandardPaths, QStorageInfo, Qt, QUrl
from PySide6.QtGui import QAbstractFileIconProvider, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialogButtonBox,
    QFileDialog,
    QHeaderView,
    QLabel,
    QListView,
    QToolButton,
    QTreeView,
    QWidget,
)

from ..preferences import Preferences, own_folder
from . import theme
from .icons import icon

SIGNS = {"mp4": "film", "m4v": "film", "mov": "film", "mkv": "film", "webm": "film", "ogv": "film", "avi": "film", "5dx": "layers",
         "motion": "axis-3d", "5dlive": "gamepad-2", "toml": "file-cog", "json": "file-code", "wav": "audio-waveform", "flac": "audio-waveform",
         "mp3": "audio-waveform", "m4a": "audio-waveform", "aac": "audio-waveform", "ogg": "audio-waveform", "txt": "file-text", "md": "file-text"}
_last = ""                                  # the folder used last, until the program ends


def disks() -> list[str]:
    """Where other disks are mounted: a second drive, a USB stick, a share - not the system's own small ones."""
    out: list[str] = []
    seen = {bytes(QStorageInfo.root().device().data())}
    for disk in QStorageInfo.mountedVolumes():
        root, device = disk.rootPath(), bytes(disk.device().data())
        if not disk.isReady() or device in seen or root.startswith(("/boot", "/snap", "/var/", "/etc", "/usr", "/run/user")) or not Path(root).is_dir():
            continue
        if (device.startswith(b"/dev/") and not device.startswith(b"/dev/loop")) or b":" in device or device.startswith(b"//"):
            seen.add(device)
            out.append(root)
    return out


class Signs(QAbstractFileIconProvider):
    """A sign for each kind of file, in the colours of the moment."""

    def __init__(self) -> None:
        super().__init__()
        self.disks = {"/", *disks()}

    def icon(self, what: object) -> QIcon:  # type: ignore[override]
        if isinstance(what, QFileInfo):
            if what.isDir():
                path = what.absoluteFilePath()
                return icon("home" if path == QDir.homePath() else "hard-drive" if path in self.disks else "folder", "ACCENT")
            return icon(SIGNS.get(what.suffix().lower(), "file"), "FG_MUTED")
        kinds = QAbstractFileIconProvider.IconType
        if what in (kinds.Computer, kinds.Drive, kinds.Network, kinds.Desktop):
            return icon("hard-drive" if what != kinds.Desktop else "monitor", "FG_MUTED")
        return icon("folder" if what == kinds.Folder else "file", "ACCENT" if what == kinds.Folder else "FG_MUTED")


def first_folder(start: str = "") -> str:
    """Where to begin: where one was last, where the files used last are, the videos, home."""
    if start:
        return start
    if _last and Path(_last).is_dir():
        return _last
    for path in Preferences.load().recent_files():
        return str(path.parent)
    videos = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
    return videos if videos and Path(videos).is_dir() else str(Path.home())


def places() -> list[QUrl]:
    """The folders beside the list."""
    where = QStandardPaths.StandardLocation
    out = [Path.home()]
    out += [Path(p) for kind in (where.DesktopLocation, where.DocumentsLocation, where.DownloadLocation, where.MoviesLocation)
            if (p := QStandardPaths.writableLocation(kind))]
    out.append(own_folder())
    seen: list[Path] = []
    for path in [*out, Path("/"), *map(Path, disks())]:
        if path.is_dir() and path not in seen:
            seen.append(path)
    return [QUrl.fromLocalFile(str(p)) for p in seen[:16]]


class FileDialog(QFileDialog):
    """Qt's own dialog in the window's look."""

    def __init__(self, parent: QWidget | None, title: str, start: str = "", kinds: str = "", save: bool = False,
                 folder: bool = False, several: bool = False) -> None:
        super().__init__(parent, title)
        self.setOption(QFileDialog.Option.DontUseNativeDialog)
        self.setAcceptMode(QFileDialog.AcceptMode.AcceptSave if save else QFileDialog.AcceptMode.AcceptOpen)
        self.setFileMode(QFileDialog.FileMode.Directory if folder else QFileDialog.FileMode.AnyFile if save else
                         QFileDialog.FileMode.ExistingFiles if several else QFileDialog.FileMode.ExistingFile)
        if folder:
            self.setOption(QFileDialog.Option.ShowDirsOnly)
        elif kinds:
            self.setNameFilter(kinds)
        self._signs = Signs()                                   # (Qt does not keep it)
        self.setIconProvider(self._signs)
        self.setViewMode(QFileDialog.ViewMode.Detail)
        begin = Path(first_folder(start)).expanduser()
        if begin.is_dir():
            self.setDirectory(str(begin))
        else:
            self.setDirectory(str(begin.parent if begin.parent.is_dir() else Path.home()))
            if save or begin.is_file():
                self.selectFile(str(begin))
        self.setSidebarUrls(places())
        for what, text in ((QFileDialog.DialogLabel.LookIn, "Folder"), (QFileDialog.DialogLabel.FileName, "Folder" if folder else "Name"),
                           (QFileDialog.DialogLabel.FileType, "Kind")):
            self.setLabelText(what, text)
        self._dress(save, folder)

    def _dress(self, save: bool, folder: bool) -> None:
        for name, sign, tip in (("backButton", "arrow-left", "Back"), ("forwardButton", "arrow-right", "Forward"),
                                ("toParentButton", "arrow-up", "The folder above"), ("newFolderButton", "folder-plus", "New folder")):
            tool = self.findChild(QToolButton, name)
            if tool is not None:
                tool.setIcon(icon(sign))
                tool.setIconSize(QSize(theme.px(17), theme.px(17)))
                tool.setToolTip(tip)
                tool.setAccessibleName(tip)
                tool.setAutoRaise(False)
        for name in ("listModeButton", "detailModeButton"):     # one way to show them is enough
            tool = self.findChild(QToolButton, name)
            if tool is not None:
                tool.hide()
        side = self.findChild(QListView, "sidebar")
        if side is not None:
            side.setMinimumWidth(theme.px(170))
            side.setIconSize(QSize(theme.px(16), theme.px(16)))
            side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            side.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        tree = self.findChild(QTreeView, "treeView")
        if tree is not None:
            tree.setIconSize(QSize(theme.px(17), theme.px(17)))
            tree.setAlternatingRowColors(False)
            tree.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            head = tree.header()
            head.setStretchLastSection(False)
            head.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            for column, width in ((1, 90), (3, 150)):
                head.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
                head.resizeSection(column, theme.px(width))
            tree.setColumnHidden(2, True)                       # the kind is what the sign says
        box = self.findChild(QDialogButtonBox)
        if box is not None:
            for b in box.buttons():
                b.setIcon(QIcon())
                if box.buttonRole(b) == QDialogButtonBox.ButtonRole.AcceptRole:
                    b.setObjectName("primary")
                    b.style().unpolish(b)                       # (Qt has looked at it already)
                    b.style().polish(b)
        self.setLabelText(QFileDialog.DialogLabel.Accept, "Save" if save else "Choose" if folder else "Open")
        if folder:                                              # (there is only one kind)
            for name in ("fileTypeLabel", "fileTypeCombo"):
                row = self.findChild(QWidget, name)
                if row is not None:
                    row.hide()
        for text in self.findChildren(QLabel):
            text.setObjectName("muted")
        layout = self.layout()
        if layout is not None:
            m = theme.px(16)
            layout.setContentsMargins(m, m, m, m)
            layout.setSpacing(theme.px(10))
        above = self.parentWidget()
        screen = (above.screen() if above is not None else None) or QGuiApplication.primaryScreen()
        room = screen.availableGeometry().size() if screen is not None else QSize(1280, 720)
        self.resize(min(theme.px(960), round(room.width() * .9)), min(theme.px(600), round(room.height() * .85)))
        theme.adopt(self)


def own_dialog() -> bool:
    """Whether the system's own dialog can be shown."""
    return sys.platform in ("win32", "darwin")


def _suffix(kinds: str) -> str:
    """The ending of the first kind of file, if it has only one: "Motion (*.motion)" -> "motion"."""
    inside = kinds.split(";;")[0].partition("(")[2].rstrip(") ").split()
    return inside[0][2:] if len(inside) == 1 and inside[0].startswith("*.") and "*" not in inside[0][2:] else ""


def _run(dialog: QFileDialog) -> list[str]:
    global _last
    out = dialog.selectedFiles() if dialog.exec() == QFileDialog.DialogCode.Accepted else []
    dialog.deleteLater()
    return _used(out)


def _used(paths: list[str]) -> list[str]:
    global _last
    if paths and paths[0]:
        first = Path(paths[0])
        _last = str(first if first.is_dir() else first.parent)
    return paths


def open_file(parent: QWidget | None, title: str, start: str = "", kinds: str = "") -> str:
    if own_dialog():
        return _used([QFileDialog.getOpenFileName(parent, title, first_folder(start), kinds)[0]])[0]
    return next(iter(_run(FileDialog(parent, title, start, kinds))), "")


def open_files(parent: QWidget | None, title: str, start: str = "", kinds: str = "") -> list[str]:
    if own_dialog():
        return _used(QFileDialog.getOpenFileNames(parent, title, first_folder(start), kinds)[0])
    return _run(FileDialog(parent, title, start, kinds, several=True))


def save_file(parent: QWidget | None, title: str, start: str = "", kinds: str = "") -> str:
    """Asks by itself before a file that is there is replaced."""
    if start and not Path(start).is_absolute():
        start = str(Path(first_folder()) / start)
    if own_dialog():
        return _used([QFileDialog.getSaveFileName(parent, title, first_folder(start), kinds)[0]])[0]
    dialog = FileDialog(parent, title, start, kinds, save=True)
    if _suffix(kinds):
        dialog.setDefaultSuffix(_suffix(kinds))
    return next(iter(_run(dialog)), "")


def choose_folder(parent: QWidget | None, title: str, start: str = "") -> str:
    if own_dialog():
        return _used([QFileDialog.getExistingDirectory(parent, title, first_folder(start))])[0]
    return next(iter(_run(FileDialog(parent, title, start, folder=True))), "")
