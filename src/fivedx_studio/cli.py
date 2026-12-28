"""``5dx`` - the one command of 5Dx Editor.

    5dx [FILE]              open the Editor (desktop application); FILE = project, video or .motion
    5dx extract ...         motion extraction on the command line            (= 5dx-extract)
    5dx controller ...      show service for the motion platforms + effects, platform tools
                                                                             (= 5dx-motion)
    5dx fx ...              effects files, venue DMX patch, live DMX tools
    5dx live ...            motion, effects and bass from a running game or a live picture
    5dx stream ...          videos from this computer to any device on the network, on one clock
    5dx play ...            interactive shows: every seat its own motion and effects, scores, prompts
    5dx server ...          the Control Server: videos by code, the master clock, headsets and platforms
                                                                             (= 5dx-server)
    5dx theatre ...         the theatre on this computer: start the Control Server and the motion
                            controller, add videos, play them by code

Every part is imported only when it is used: the show service (``5dx controller run``) never
loads the desktop toolkit, video analysis or the editor.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import PRODUCT_TITLE, __version__, reader_gone, setup_console

USAGE = f"""{PRODUCT_TITLE} {__version__}

usage: 5dx [FILE]                 open the Editor; FILE is a project (.5dx), a video, a .motion file
                                  or a recorded live session (.5dlive)
       5dx extract COMMAND ...    video -> .motion on the command line (info, generate, validate, ...)
       5dx controller COMMAND ... show service: run, check-config, check-platform, play-local, ...
       5dx fx COMMAND ...         effects: info, embed, check-patch, check, play, fire, monitor, ...
       5dx live COMMAND ...       live: sources, monitor, run, sim, info, convert, sender, ...
       5dx stream COMMAND ...     stream videos to any device: serve, check, prepare, test-video, probe, ...
       5dx play COMMAND ...       interactive shows: run, check, blocks, bots, send, status, addon, ...
       5dx server COMMAND ...     Control Server: serve, init, device-key, user, backup, restore, ...
       5dx theatre COMMAND ...    the theatre on this computer: up, down, status, platform, add, play, stop, players, ...
       5dx version

'5dx <part> --help' lists the commands of a part. Three parts are commands of their own as well:
5dx-extract = '5dx extract', 5dx-motion = '5dx controller', 5dx-server = '5dx server'.
"""

STUDIO = ("studio", "gui")
CONTROLLER = ("controller", "motion", "show")
EXTRACT = ("extract", "extractor")
FX = ("fx", "effects")
LIVE = ("live",)
STREAM = ("stream", "streaming")
PLAY = ("play", "interactive")
SERVER = ("server", "control-server")
THEATRE = ("theatre",)

NEEDS_SERVER = (
    "error: the Control Server needs its packages, which are not installed here ({exc}).\n"
    "       Install them from the package's folder:  pip install \".[server]\""
)


NEEDS_STUDIO = (
    "error: {what} needs the workstation packages, which are not installed here ({exc}).\n"
    "       Install them from the package's folder:  pip install \".[studio]\"   (the show service and '5dx fx' work without them)"
)


def _studio(argv: list[str]) -> int:
    try:
        from .gui.main_window import main as gui_main
    except ImportError as exc:  # a show PC: installed without the desktop packages
        print(NEEDS_STUDIO.format(what="the Editor window", exc=exc), file=sys.stderr)
        return 2
    return gui_main(["5dx", *argv])


def _extract(argv: list[str], prog: str) -> int:
    try:
        from fivedx_extractor.cli import main as extract_main
    except ImportError as exc:
        print(NEEDS_STUDIO.format(what="motion extraction", exc=exc), file=sys.stderr)
        return 2
    return extract_main(argv, prog=prog)


def extract_entry() -> int:
    """The command `5dx-extract` (= `5dx extract`)."""
    setup_console()
    return _extract(sys.argv[1:], "5dx-extract")


def studio_entry() -> int:
    """The desktop launcher `5dx-editor`."""
    setup_console()
    return _studio(sys.argv[1:])


def main(argv: list[str] | None = None) -> int:
    try:
        setup_console()                           # (inside the try: Stop may come before the program has begun)
        code = _dispatch(argv)
        sys.stdout.flush()                        # inside the try: a reader that has gone (| head) shows here
        return code
    except BrokenPipeError:
        return reader_gone()
    except KeyboardInterrupt:                     # Ctrl+C, or Stop in the Tools window: an end, not an error
        return 130


def _dispatch(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return _studio([])
    head, rest = args[0], args[1:]
    if head in ("-h", "--help", "help"):
        print(USAGE, end="")
        return 0
    if head in ("-V", "--version", "version"):
        print(__version__)
        return 0
    if head in STUDIO:
        return _studio(rest)
    if head in CONTROLLER:
        from fivedx_motion.cli import main as controller_main

        return controller_main(rest, prog=f"5dx {head}")
    if head in EXTRACT:
        return _extract(rest, f"5dx {head}")
    if head in FX:
        from fivedx_fx.cli import main as fx_main

        return fx_main(rest, prog=f"5dx {head}")
    if head in LIVE:
        from fivedx_live.cli import main as live_main

        return live_main(rest, prog=f"5dx {head}")
    if head in STREAM:
        from fivedx_stream.cli import main as stream_main

        return stream_main(rest, prog=f"5dx {head}")
    if head in PLAY:
        from fivedx_play.cli import main as play_main

        return play_main(rest, prog=f"5dx {head}")
    if head in SERVER:
        try:
            import fastapi  # noqa: F401
            import sqlalchemy  # noqa: F401
            import uvicorn  # noqa: F401
        except ImportError as exc:
            print(NEEDS_SERVER.format(exc=exc), file=sys.stderr)
            return 2
        from fivedx_server.cli import main as server_main

        return server_main(rest, prog=f"5dx {head}")
    if head in THEATRE:
        from .theatre import main as theatre_main

        return theatre_main(rest, prog=f"5dx {head}")
    if not head.startswith("-") and Path(head).exists():
        return _studio(args)
    print(f"5dx: unknown command or file '{head}'\n\n{USAGE}", end="", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
