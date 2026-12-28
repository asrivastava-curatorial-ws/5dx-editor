"""Python's garbage is collected in the thread of the windows, and nowhere else.

Python looks for garbage (objects that hold each other and that nobody else holds) in whichever thread
makes the next object. A closed dialog, a menu that was open: such garbage often contains objects of Qt.
Collected in the thread of an analysis, a show or a poll, a Qt object is destroyed there: Qt holds a lock
of its connections and waits for Python, while the windows' thread holds Python and waits for that lock.
From then on the program stands still for ever.

So the collector is switched off, and a timer in the windows' thread does its work instead.
"""

from __future__ import annotations

import gc

import shiboken6
from PySide6.QtCore import QCoreApplication, QTimer

EVERY_MS = 1000
_timer: QTimer | None = None


def sweep() -> None:
    """What Python's own collector would do now: the youngest objects often, the old ones seldom."""
    for generation, (count, limit) in reversed(list(enumerate(zip(gc.get_count(), gc.get_threshold(), strict=True)))):
        if limit and count > limit:
            gc.collect(generation)
            return


def collect_here(app: QCoreApplication) -> None:
    """From now on garbage is collected in this thread, that of `app` and its windows. Again: no harm."""
    global _timer
    gc.disable()
    if _timer is None or not shiboken6.isValid(_timer):
        _timer = QTimer(app)
        _timer.setInterval(EVERY_MS)
        _timer.timeout.connect(sweep)
        _timer.start()
