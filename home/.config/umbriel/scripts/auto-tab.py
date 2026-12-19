#!/usr/bin/env python3
# Maximum 2 stacked windows per column in Umbriel.
#   Column goes from 2 to 3+ windows -> switch it to tabbed mode.
#   A column that this script put in tabs drops to 2 or fewer -> switch back to stacked.
# Umbriel only changes the focused column mode, so the change is applied
# when the column has focus (when stacking with Mod+[ / Mod+, it already has focus).
# A manual Mod+W is respected: act only on transitions, not on every event.
import fcntl
import json
import os
import select
import subprocess
import sys

MAX_STACK = 2
DEBOUNCE = 0.08  # seconds: layout events arrive in bursts

lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "umbriel-auto-tab.lock"), "w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(0)  # another instance is already running


def umbriel_json(*args):
    out = subprocess.run(["umbriel", *args, "--json"], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return None


def set_display(mode):
    subprocess.run(["umbriel", "msg", "column-set-display", mode], capture_output=True)


prev_size = {}  # window -> size of its column on the previous pass
auto_tabbed = set()  # windows in columns that this script put in tabs
pending = {}  # window -> "tabbed" | "normal", to apply when its column has focus


def tick():
    windows = umbriel_json("windows")
    if not isinstance(windows, list):
        return
    columns, focused = {}, None
    for w in windows:
        col = w.get("column", -1)
        if w.get("floating") or not isinstance(col, int) or col < 0:
            continue
        columns.setdefault((w.get("workspace", ""), col), []).append(w["id"])
        if w.get("active"):
            focused = w["id"]

    alive = set()
    for ids in columns.values():
        size = len(ids)
        alive.update(ids)
        before = max((prev_size.get(i, 0) for i in ids), default=0)
        if size > MAX_STACK and before <= MAX_STACK:
            for i in ids:
                pending[i] = "tabbed"
        elif size <= MAX_STACK and any(i in auto_tabbed for i in ids):
            for i in ids:
                pending[i] = "normal"
        for i in ids:
            prev_size[i] = size

    for d in (prev_size, pending):
        for i in [i for i in d if i not in alive]:
            del d[i]
    auto_tabbed.intersection_update(alive)

    if focused in pending:
        col = next(ids for ids in columns.values() if focused in ids)
        mode = pending[focused]
        set_display(mode)
        for i in col:
            pending.pop(i, None)
            (auto_tabbed.add if mode == "tabbed" else auto_tabbed.discard)(i)


stream = subprocess.Popen(
    ["umbriel", "subscribe", "windows,workspaces"],
    stdout=subprocess.PIPE,
    bufsize=0,
)
fd = stream.stdout.fileno()
tick()
dirty = False
while True:
    ready, _, _ = select.select([fd], [], [], DEBOUNCE if dirty else None)
    if ready:
        if not os.read(fd, 65536):
            break  # umbriel closed
        dirty = True
    elif dirty:
        dirty = False
        tick()
