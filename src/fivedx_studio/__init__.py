"""5Dx Editor: one program for authoring (motion extraction, scene detection, the timeline for
motion, vibration and effects) and for the show-time controller (synchronised motion and effects playback)."""

from typing import Any

__version__ = "6.0.0"
PRODUCT_NAME = "5Dx-Editor"         # in file names and in the files this program writes
PRODUCT_TITLE = "5Dx Editor"        # as people read it


def frozen() -> bool:
    """True in a build made with PyInstaller (the Windows installer): one program file, no Python beside it."""
    import sys

    return bool(getattr(sys, "frozen", False))


def self_command() -> list[str]:
    """The command that starts this program again - for the parts that run as a process of their own
    (a live show's engine, the stream server). Follow it with the arguments, e.g. ``"live", "run"``."""
    import sys
    from pathlib import Path

    if frozen():                                # the command-line program lies next to the window's program
        exe = Path(sys.executable)
        console = exe.with_name("5dx.exe" if exe.suffix.lower() == ".exe" else "5dx")
        return [str(console if console.exists() else exe)]
    return [sys.executable, *(["-I"] if sys.flags.isolated else []), "-m", "fivedx_studio"]


def child_flags() -> int:
    """``creationflags`` for ``subprocess.Popen`` of such a process: on Windows it gets no console window of
    its own (elsewhere there is nothing to ask for: 0)."""
    import subprocess
    import sys

    if sys.platform == "win32":
        return int(subprocess.CREATE_NO_WINDOW)
    return 0


WINDOW_ENV = "FIVEDX_WINDOW"        # "1" for a process whose keys and end come from the Editor's Tools window
_typed: Any = None                  # the keys that window sent, not yet read


def typed_keys() -> Any:
    """In a process that the Tools window started: the queue of the keys its buttons send (None elsewhere)."""
    return _typed


STATE_MARK = "\x1e"                 # begins a line that is not text but the state of a show, as JSON


def tell_window(state: Any) -> None:
    """In a process that the window started: the state of the show as data, for the page that shows it."""
    if _typed is not None:
        import json
        import sys

        sys.stdout.write(STATE_MARK + json.dumps(state, default=str) + "\n")
        sys.stdout.flush()


def rewrites_line(stream: Any) -> bool:
    """Whether a status line may be written over the one before it ("\\r"): in a terminal, and in the Tools
    window, which shows such a line in a place of its own. Elsewhere (a file, a pipe) each one is a new line."""
    return _typed is not None or bool(stream.isatty())


def _listen_to_window() -> None:
    """The standard input of such a process carries single keys, as a terminal would, and the wish to end:
    the character of Ctrl+C, or the end of the input - then the window is gone. Both do what Ctrl+C does
    in a terminal, so that a platform goes to rest and files are closed properly."""
    import _thread
    import os
    import queue
    import signal
    import sys
    import threading

    global _typed
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace", line_buffering=True)     # a window reads as it is written
    if sys.stdin is None:
        return
    if signal.getsignal(signal.SIGINT) is signal.SIG_IGN:    # (inherited, when a script started the Editor in the background)
        signal.signal(signal.SIGINT, signal.default_int_handler)
    keys: queue.SimpleQueue[str] = queue.SimpleQueue()
    _typed = keys
    fd = sys.stdin.fileno()

    def listen() -> None:
        while True:
            try:
                got = os.read(fd, 64)
            except OSError:
                got = b""
            if not got or b"\x03" in got:
                if sys.platform == "win32":
                    _thread.interrupt_main()
                else:                                # a real signal also wakes a program that waits
                    os.kill(os.getpid(), signal.SIGINT)
                return
            for char in got.decode("ascii", "ignore"):
                keys.put(char)

    threading.Thread(target=listen, name="window input", daemon=True).start()


def setup_console() -> None:
    """Make writing to the terminal safe everywhere. A program without a console (the window's program
    on Windows) has no output streams at all: it gets ones that go nowhere. On Windows, text goes out as
    UTF-8 whatever the console's code page is - a quotation mark or an arrow must not end the program -
    and the console is told to understand the cursor movements of the status lines."""
    import os
    import sys

    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    if os.environ.pop(WINDOW_ENV, "") == "1":       # (not handed on to processes this one starts)
        _listen_to_window()
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    try:
        import ctypes

        kernel = ctypes.windll.kernel32
        for which in (-11, -12):                # the standard output and error handles
            handle = kernel.GetStdHandle(which)
            mode = ctypes.c_uint32()
            if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel.SetConsoleMode(handle, mode.value | 0x0004)      # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except (AttributeError, OSError, ValueError):
        pass


def reader_gone() -> int:
    """For the command-line entry points: whoever was reading the output (`head`, `grep -q`, a closed
    terminal) has stopped reading. That is not an error: end quietly, and point the standard output
    at nothing so that the interpreter's own shutdown does not complain either."""
    import os
    import sys

    try:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    except (OSError, ValueError):
        pass
    return 0
