"""For every test run."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from typing import Any

import pytest

# the Editor's preferences of whoever runs the tests are neither read nor changed
os.environ["FIVEDX_PREFERENCES"] = os.path.join(tempfile.mkdtemp(prefix="fivedx-tests-"), "editor.json")


@pytest.fixture(autouse=True)
def no_box_waits(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """A question or a message nobody answers would hold a test for ever: it fails instead, with the words."""
    import sys

    boxes = sys.modules.get("fivedx_studio.gui.boxes")
    if boxes is not None:
        def choose(_parent: Any, title: str, text: str, *_more: Any, **_named: Any) -> str:
            raise AssertionError(f"a box waits for an answer: {title}: {text}")

        monkeypatch.setattr(boxes.Box, "choose", staticmethod(choose))
    yield


@pytest.fixture(autouse=True)
def garbage_as_in_the_program() -> Iterator[None]:
    """Once there is a window, garbage is collected in its thread only (fivedx_studio.gui.garbage), as in the
    program; here also after each test, because most of them run no events."""
    import sys

    qt = sys.modules.get("PySide6.QtCore")
    app = qt.QCoreApplication.instance() if qt is not None else None
    if app is None:
        yield
        return
    from fivedx_studio.gui import garbage

    garbage.collect_here(app)
    yield
    garbage.sweep()


def pytest_sessionfinish(session: Any, exitstatus: Any) -> None:
    """Destroy the Qt objects the tests left behind - here, one after the other.

    Left to the end of the process, PySide destroys what Python still owns in no particular order, and
    with the windows of a whole test run that has ended in a crash after every test had passed. The
    application does the same for its own windows when it ends (fivedx_studio.gui.theme.dispose)."""
    try:
        import shiboken6
        from PySide6.QtCore import QCoreApplication, QObject, QThread
    except ImportError:
        return
    app = QCoreApplication.instance()
    if app is None:
        return
    for obj in shiboken6.getAllValidWrappers():
        if not isinstance(obj, QObject) or obj is app or not shiboken6.isValid(obj) or not shiboken6.ownedByPython(obj):
            continue
        if isinstance(obj, QThread) and obj.isRunning():
            continue
        shiboken6.delete(obj)
