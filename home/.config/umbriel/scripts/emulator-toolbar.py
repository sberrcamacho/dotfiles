#!/usr/bin/env python3
# Android Emulator (X11 via xwayland-satellite) on Umbriel: keeps the narrow side
# toolbar window ("Emulator") in its own column immediately to the right of the
# emulator so they scroll together as in X11.
# Xwayland satellite cannot position the toolbar, and if focus was on another X11
# app when the emulator started, it attaches the toolbar to that app (see Spotify
# on Wayland).
# Umbriel opens the toolbar floating (fixed size): on first sight it is moved into
# tiling. If either window is later made floating manually, it is left alone.
import fcntl
import json
import os
import select
import subprocess
import sys

APP_ID = "Emulator"
DEBOUNCE = 0.08

lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "umbriel-emulator-toolbar.lock"), "w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(0)  # another instance is already running


def umbriel(*args):
    return subprocess.run(["umbriel", "msg", *args], capture_output=True, text=True)


def umbriel_json(*args):
    out = subprocess.run(["umbriel", *args, "--json"], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return None


seen = set()  # emulator windows already seen (only force tiling on open)


def restore_focus(focused, bar_id):
    if focused is not None and focused != bar_id:
        umbriel("window-focus", focused)


def tick():
    windows = umbriel_json("windows")
    if not isinstance(windows, list):
        return
    emu = [w for w in windows if w.get("app_id") == APP_ID]
    main = next((w for w in emu if (w.get("title") or "").startswith("Android Emulator")), None)
    bar = next((w for w in emu if w.get("title") == APP_ID and w.get("w", 0) < 120), None)
    for w in (main, bar):
        if w and w["id"] not in seen:
            seen.add(w["id"])
            if w.get("floating"):
                umbriel("window-toggle-floating", w["id"])
                return  # layout changes; the next event handles the rest
    if not main or not bar or main.get("floating") or bar.get("floating"):
        return
    focused = next((w["id"] for w in windows if w.get("active")), None)
    bar_id = bar["id"]

    if bar.get("workspace") != main.get("workspace"):
        workspaces = umbriel_json("workspaces")
        ws = next((s for s in workspaces or [] if s.get("id") == main.get("workspace")), None)
        if ws and ws.get("index") is not None:
            umbriel("window-focus", bar_id)
            args = ["window-move-to-workspace-silent", "--index", str(ws["index"])]
            if ws.get("output"):
                args += ["--output", ws["output"]]
            umbriel(*args)
            restore_focus(focused, bar_id)
        return  # the next event places it in its column

    mcol = main.get("column")
    bcol = bar.get("column")
    brow = bar.get("row")
    if not isinstance(mcol, int) or mcol < 0 or not isinstance(bcol, int) or bcol < 0:
        return
    if bcol == mcol + 1 and brow == 0:
        return

    umbriel("window-focus", bar_id)

    # If the toolbar shares a column with another window, move it to its own column.
    same_col = [
        w for w in windows
        if not w.get("floating")
        and w.get("workspace") == bar.get("workspace")
        and w.get("column") == bcol
    ]
    if bcol == mcol or len(same_col) > 1:
        umbriel("window-consume-or-expel-right")
        restore_focus(focused, bar_id)
        return  # the next event moves it next to the emulator

    # Umbriel has no move-column-to-index; move the column step by step.
    if bcol < mcol:
        action, count = "column-move-right", mcol - bcol
    elif bcol > mcol + 1:
        action, count = "column-move-left", bcol - (mcol + 1)
    else:
        action, count = None, 0
    for _ in range(count):
        umbriel(action)
    restore_focus(focused, bar_id)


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
