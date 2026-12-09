"""The android-ui script finds nodes by label from a uiautomator dump."""

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "android_ui", REPO / "plugins" / "android-ui" / "skills" / "android-ui" / "ui.py"
)
assert spec and spec.loader
ui = importlib.util.module_from_spec(spec)
sys.modules["android_ui"] = ui
spec.loader.exec_module(ui)

DUMP = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" content-desc="" bounds="[0,0][1080,2400]">
    <node text="Search" content-desc="" bounds="[0,100][200,200]" />
    <node text="" content-desc="Search notes" bounds="[900,100][1000,200]" />
    <node text="John 3:16" content-desc="" bounds="[0,300][1080,400]" />
    <node text="" content-desc="" bounds="[0,500][10,510]" />
  </node>
</hierarchy>"""


def test_parse_keeps_labelled_nodes_with_their_centres() -> None:
    nodes = ui.parse_nodes(DUMP)
    assert [(n.label, n.x, n.y) for n in nodes] == [
        ("Search", 100, 150),
        ("Search notes", 950, 150),
        ("John 3:16", 540, 350),
    ]


def test_exact_match_ignores_longer_labels() -> None:
    hits = ui.matching(ui.parse_nodes(DUMP), "Search", contains=False)
    assert [n.label for n in hits] == ["Search"]


def test_contains_match_checks_text_and_content_desc() -> None:
    hits = ui.matching(ui.parse_nodes(DUMP), "Search", contains=True)
    assert [n.label for n in hits] == ["Search", "Search notes"]
