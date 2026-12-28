"""The functions of the command line as data for the Tools window: none missing, none without a plain title,
every option reachable, and what a form gives arrives at the command."""

from __future__ import annotations

import argparse
import re
import shlex
import subprocess

import pytest

from fivedx_studio import commands
from fivedx_studio.commands import FOLDER, OPEN, PARTS, PATHS, SAVE, TITLES, Command, Field, every, find

pytest.importorskip("cv2")
EVERY = every()
IDS = [" ".join(c.id) for c in EVERY]


def test_every_command_has_a_plain_title_and_an_explanation() -> None:
    assert {c.id for c in EVERY} == set(TITLES), "a command was added or renamed: give it a title in fivedx_studio.commands"
    assert len(set(TITLES.values())) == len(TITLES)
    for c in EVERY:
        assert c.help, c.id
        for f in c.all_fields:
            assert f.label and f.help, (c.id, f.dest)
    assert {c.part.name for c in EVERY} == {p.name for p in PARTS}


def test_what_is_said_about_commands_is_about_commands_that_exist() -> None:
    known = {c.id for c in EVERY}
    assert commands.RUNS <= known and commands.DEVELOPER <= known and set(commands.KEYS) <= commands.RUNS
    options = {(*c.id, f.dest) for c in EVERY for f in c.fields}
    for table in (commands._FILES_OF, commands._LABELS_OF, commands._CHOICES):
        assert set(table) <= options, sorted(set(table) - options)
    for name, main in commands._MAIN_OF.items():
        assert main <= {f.dest for f in find(*name).fields}, name


@pytest.mark.parametrize("c", EVERY, ids=IDS)
def test_every_option_in_the_help_text_is_a_field(c: Command) -> None:
    """Counted from what the command line prints, not from the way the fields are found."""
    parser = c.parser
    for name in c.path:
        parser = next(a.choices[name] for a in parser._actions if isinstance(a.choices, dict) and name in a.choices)
    flags = set(re.findall(r"^  (?:-\w[^,]*, )?(--[a-z0-9-]+)", parser.format_help(), re.M)) - {"--help"}
    assert flags == {f.flag for f in c.fields if f.flags}
    assert len(c.fields) == len([a for a in parser._actions if a.dest != "help" and a.help != argparse.SUPPRESS])


def sample(f: Field) -> object:
    """Something this option takes."""
    if f.kind in ("flag", "yesno"):
        return True
    if f.kind == "choice":
        return f.choices[-1]
    if f.kind == "int":
        return "7"
    if f.kind == "float":
        return "-1.5" if f.dest in ("by", "gain") else "2.5"
    if f.kind == "pose":
        return "-0.01,0,0.002,0,-0.05,0"
    if f.kind == "password":
        return "secret-word"
    if f.kind == PATHS or f.many:
        return ["a b.mp4", "c.mp4"] if f.kind in (PATHS, OPEN) else ["yaw=-1", "roll=0"] if f.dest == "axis" else ["3", "4"]
    if f.kind in (OPEN, SAVE, FOLDER):
        return "/some where/file.toml"
    return "word"


@pytest.mark.parametrize("c", EVERY, ids=IDS)
def test_what_a_form_gives_arrives_at_the_command(c: Command) -> None:
    values = {f.dest: sample(f) for f in c.all_fields}
    assert c.problem(values) == "", c.text(values)
    got = vars(c.parser.parse_args(c.argv(values)[1:]))
    for f in c.all_fields:
        wanted, arrived = values[f.dest], got[f.dest]
        if f.kind == "password":
            assert arrived is True                              # the word itself goes through the standard input
            assert "secret-word" not in c.text(values)
        elif isinstance(wanted, list):
            assert [str(v) for v in arrived] == wanted, f.dest
        elif f.kind == "pose":
            assert [float(v) for v in arrived] == [float(v) for v in str(wanted).split(",")]
        elif f.kind in ("int", "float"):
            assert float(arrived) == float(str(wanted)), f.dest
        else:
            assert str(arrived) == str(wanted), f.dest
    assert shlex.split(c.text(values)) == ["5dx", *c.argv(values)]
    # nothing given: only what is needed is asked for
    needed = [f for f in c.all_fields if f.required]
    assert c.problem({}) == (f"{needed[0].label} is missing." if needed else "")


def test_wrong_values_are_refused_before_anything_starts() -> None:
    nudge = find("controller", "nudge")
    assert "Actuator" in nudge.problem({"platform": "p.toml"})
    assert "invalid int value: 'two'" in nudge.problem({"platform": "p.toml", "actuator": "two", "by": "3"})
    assert nudge.problem({"platform": "p.toml", "actuator": "2", "by": "-3"}) == ""
    assert "invalid choice" in find("play", "send").problem({"what": "nonsense", "name": "x"})


def test_a_command_can_be_copied_for_the_shell_of_the_computer(monkeypatch: pytest.MonkeyPatch) -> None:
    check = find("controller", "check-platform")
    assert check.text({"platform": "/my files/a.toml"}) == "5dx controller check-platform '/my files/a.toml'"
    monkeypatch.setattr("sys.platform", "win32")
    assert check.text({"platform": "C:\\my files\\a.toml"}) == '5dx controller check-platform "C:\\my files\\a.toml"'
    assert subprocess.list2cmdline(["a b"]) == '"a b"'


def test_the_games_say_what_to_switch_on() -> None:
    assert "5300" in commands.source_note("forza") and "Data Out" in commands.source_note("forza")
    assert commands.source_note("nothing") == ""
    assert "forza" in next(f for f in find("live", "run").fields if f.dest == "source").choices
