"""Each plugin keeps a copy of the root LICENSE, because a marketplace install copies only the plugin folder."""

import json
from pathlib import Path
from typing import cast

import pytest

REPO = Path(__file__).resolve().parent.parent
MARKETPLACE = cast(
    dict[str, list[dict[str, str]]],
    json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text()),
)
PLUGINS = [REPO / p["source"] for p in MARKETPLACE["plugins"]]
assert PLUGINS, "marketplace.json lists no plugins"


@pytest.mark.parametrize("plugin", PLUGINS, ids=[p.name for p in PLUGINS])
def test_plugin_license_matches_root(plugin: Path) -> None:
    copy = plugin / "LICENSE"
    assert copy.is_file(), f"{copy} is missing: copy LICENSE from the repository root"
    assert copy.read_bytes() == (REPO / "LICENSE").read_bytes(), (
        f"{copy} differs from LICENSE at the repository root: copy it again"
    )
