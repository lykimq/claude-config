"""Drive an Android app through adb, one step per argument (no argument lists the steps).
The device is the one adb picks: set ANDROID_SERIAL when more than one is attached."""

import functools
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

STEPS = """steps:
  tap:LABEL     tap the node whose text or content-desc is LABEL (waits up to 15 s)
  tap~:TEXT     tap the node whose text or content-desc contains TEXT
  long:LABEL    long-press the node whose text or content-desc is LABEL
  texts         print every visible text and content-desc with its centre
  type:TEXT     type TEXT into the focused field
  key:KEY       send a key event, for example BACK, ENTER, 4
  back          send BACK
  swipe:up      scroll the content up (also down, left, right)
  shot:PATH     save a PNG screenshot to PATH
  wait:SECONDS  sleep
  start:PKG     launch the app's launcher activity
  stop:PKG      force-stop the app
  crash         print the last lines of the crash log"""
SETTLE_S = 1.2
FIND_TIMEOUT_S = 15.0
DUMP = "/sdcard/ui.xml"


@dataclass(frozen=True)
class Node:
    text: str
    desc: str
    x: int
    y: int

    @property
    def label(self) -> str:
        return self.text or self.desc


@functools.cache
def adb_path() -> str:
    sdk = os.environ.get("ANDROID_HOME") or str(Path.home() / "Android" / "Sdk")
    for candidate in (Path(sdk) / "platform-tools" / "adb", shutil.which("adb")):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    sys.exit(f"adb not found in {sdk}/platform-tools or on PATH: set ANDROID_HOME")


def adb(*args: str) -> bytes:
    run = subprocess.run([adb_path(), *args], check=False, capture_output=True)
    if run.returncode:
        sys.exit(f"adb {' '.join(args)} failed: {run.stderr.decode().strip()}")
    return run.stdout


def parse_nodes(xml: str) -> list[Node]:
    nodes = []
    for n in ET.fromstring(xml).iter("node"):
        text, desc = n.get("text") or "", n.get("content-desc") or ""
        if not (text or desc):
            continue
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", n.get("bounds", "")))
        nodes.append(Node(text, desc, (x1 + x2) // 2, (y1 + y2) // 2))
    return nodes


def matching(nodes: list[Node], label: str, contains: bool) -> list[Node]:
    if contains:
        return [n for n in nodes if label in n.text or label in n.desc]
    return [n for n in nodes if label in (n.text, n.desc)]


def dump() -> list[Node]:
    # uiautomator refuses to dump while the screen animates, so retry.
    for _ in range(3):
        dumped = subprocess.run(
            [adb_path(), "shell", "uiautomator", "dump", DUMP],
            check=False,
            capture_output=True,
        )
        if dumped.returncode == 0:
            return parse_nodes(adb("exec-out", "cat", DUMP).decode())
        time.sleep(1)
    sys.exit("uiautomator dump failed three times: is the screen on and unlocked?")


def find(label: str, contains: bool) -> Node:
    end = time.monotonic() + FIND_TIMEOUT_S
    while True:
        nodes = dump()
        hits = matching(nodes, label, contains)
        if hits:
            if len(hits) > 1:
                print(f"{label!r}: {len(hits)} matches, using the first")
            return hits[0]
        if time.monotonic() > end:
            shown = sorted({n.label[:40] for n in nodes})
            sys.exit(
                f"no node {'containing' if contains else 'labelled'} {label!r}; on screen: {shown}"
            )
        time.sleep(1)


def screen_size() -> tuple[int, int]:
    found = re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size").decode())
    if not found:
        sys.exit("adb shell wm size printed no size")
    w, h = found[-1]
    return int(w), int(h)


def swipe(direction: str) -> None:
    # Start and end points as fractions of the screen width and height.
    moves = {
        "up": (0.5, 0.75, 0.5, 0.25),
        "down": (0.5, 0.25, 0.5, 0.75),
        "left": (0.8, 0.5, 0.2, 0.5),
        "right": (0.2, 0.5, 0.8, 0.5),
    }
    if direction not in moves:
        sys.exit(f"swipe direction {direction!r} is not one of {sorted(moves)}")
    w, h = screen_size()
    x1, y1, x2, y2 = moves[direction]
    points = (int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))
    adb("shell", "input", "swipe", *map(str, points), "300")


def run_step(step: str) -> None:
    kind, _, arg = step.partition(":")
    if kind in ("tap", "tap~", "long"):
        node = find(arg, contains=kind == "tap~")
        xy = (str(node.x), str(node.y))
        if kind == "long":
            adb("shell", "input", "swipe", *xy, *xy, "800")
        else:
            adb("shell", "input", "tap", *xy)
        print(f"{kind} {node.label!r} at {node.x},{node.y}")
    elif kind == "texts":
        for n in dump():
            print(f"{n.y:5} {n.x:5}  {n.text!r} {n.desc!r}")
        return
    elif kind == "type":
        adb("shell", "input", "text", shlex.quote(arg.replace(" ", "%s")))
    elif kind in ("key", "back"):
        adb("shell", "input", "keyevent", arg or "BACK")
    elif kind == "swipe":
        swipe(arg)
    elif kind == "shot":
        Path(arg).write_bytes(adb("exec-out", "screencap", "-p"))
        print(f"saved {arg}")
        return
    elif kind == "wait":
        time.sleep(float(arg))
        return
    elif kind == "start":
        adb("shell", "monkey", "-p", arg, "-c", "android.intent.category.LAUNCHER", "1")
    elif kind == "stop":
        adb("shell", "am", "force-stop", arg)
        return
    elif kind == "crash":
        print(
            adb("logcat", "-b", "crash", "-d", "-t", "40").decode()
            or "crash log is empty"
        )
        return
    else:
        sys.exit(f"unknown step {step!r}\n{STEPS}")
    time.sleep(SETTLE_S)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(f"usage: ui.py STEP [STEP ...]\n{STEPS}")
    for step in sys.argv[1:]:
        run_step(step)


if __name__ == "__main__":
    main()
