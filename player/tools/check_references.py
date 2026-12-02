"""Static cross-reference check for this GDScript project (works without a Godot runtime).

Usage: python3 tools/check_references.py .        (exit code 1 when a problem is found)

For every project class (class_name) collect members (func/var/const/signal/enum, including
inherited project classes). Then find accesses `x.member` where the static type of `x` is a
project class (typed vars/params, `:= Class.new(...)`, `Class.static_call`) and report members
that do not exist. Engine classes are not checked.
"""

import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
files = sorted(p for p in root.rglob("*.gd") if ".godot" not in p.parts)
classes = {}  # name -> {"extends": str, "members": set, "path": str}
path_class = {}
for p in files:
    text = p.read_text()
    cn = re.search(r"^class_name\s+(\w+)", text, re.MULTILINE)
    ext = re.search(r'^extends\s+("?[\w./:]+"?)', text, re.MULTILINE)
    members = set(re.findall(r"^(?:static\s+)?func\s+(\w+)", text, re.MULTILINE))
    members |= set(re.findall(r"^(?:static\s+)?var\s+(\w+)", text, re.MULTILINE))
    members |= set(re.findall(r"^@onready\s+var\s+(\w+)", text, re.MULTILINE))
    members |= set(re.findall(r"^const\s+(\w+)", text, re.MULTILINE))
    members |= set(re.findall(r"^signal\s+(\w+)", text, re.MULTILINE))
    members |= set(re.findall(r"^enum\s+(\w+)", text, re.MULTILINE))
    for m in re.finditer(r"^enum\s+\w*\s*\{([^}]*)\}", text, re.MULTILINE):
        members |= set(re.findall(r"(\w+)", m.group(1)))
    name = cn.group(1) if cn else "res://" + p.relative_to(root).as_posix()
    classes[name] = {"extends": ext.group(1).strip('"') if ext else "", "members": members, "path": str(p)}
    path_class["res://" + p.relative_to(root).as_posix()] = name


def all_members(name, seen=()):
    c = classes.get(name)
    if c is None or name in seen:
        return set(), False
    mem = set(c["members"])
    base = c["extends"]
    complete = True
    if base.startswith("res://"):
        base = path_class.get(base, base)
    if base in classes:
        m2, comp2 = all_members(base, seen + (name,))
        mem |= m2
        complete = comp2
    elif base in ("RefCounted", "Object"):
        mem |= OBJECT_MEMBERS
    else:
        complete = False  # engine base (Node...): engine members unknown
    return mem, complete


OBJECT_MEMBERS = {
    "get",
    "set",
    "call",
    "callv",
    "connect",
    "disconnect",
    "emit_signal",
    "has_method",
    "has_signal",
    "is_connected",
    "get_class",
    "is_class",
    "free",
    "notification",
    "set_meta",
    "get_meta",
    "has_meta",
    "get_property_list",
    "get_method_list",
    "get_script",
    "set_script",
    "call_deferred",
    "set_deferred",
    "get_instance_id",
    "to_string",
    "reference",
    "unreference",
    "get_reference_count",
    "init_ref",
    "get_signal_list",
    "is_queued_for_deletion",
}
ENGINE_OK = {
    "new",
    "get",
    "set",
    "call",
    "emit",
    "connect",
    "disconnect",
    "is_connected",
    "has_method",
    "queue_free",
    "free",
    "duplicate",
    "get_class",
    "is_class",
    "has_signal",
    "callv",
    "bind",
}
problems = []
for p in files:
    text = p.read_text()
    own = path_class.get("res://" + p.relative_to(root).as_posix())
    types = {}
    for m in re.finditer(r"\b(?:var|const)\s+(\w+)\s*:\s*(\w+)", text):
        types[m.group(1)] = m.group(2)
    for m in re.finditer(r"\b(?:var|const)\s+(\w+)\s*:=\s*(\w+)\.new\(", text):
        types[m.group(1)] = m.group(2)
    for m in re.finditer(r"[(,]\s*(\w+)\s*:\s*(\w+)", text):
        types.setdefault(m.group(1), m.group(2))
    for lineno, line in enumerate(text.splitlines(), 1):
        code = line.split("#", 1)[0]
        code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', code)
        for m in re.finditer(r"\b(\w+)\.(\w+)", code):
            obj, member = m.group(1), m.group(2)
            cls = obj if obj in classes else types.get(obj)
            if cls not in classes:
                continue
            mem, complete = all_members(cls)
            if member in mem or member in ENGINE_OK:
                continue
            if not complete and not member.startswith("_"):
                continue  # engine base class: only project-style private names can be checked
            problems.append(f"{p.relative_to(root)}:{lineno}: {obj}.{member} not found in {cls}")
for pr in problems:
    print(pr)
print(f"{len(files)} files, {len(classes)} classes, {len(problems)} problem(s)")
sys.exit(1 if problems else 0)
