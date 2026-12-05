"""Each plugin ships the repository's LICENSE, because a marketplace install copies only the plugin folder."""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PLUGINS = sorted(p.parent for p in REPO.glob("plugins/*/.claude-plugin"))


@pytest.mark.parametrize("plugin", PLUGINS, ids=[p.name for p in PLUGINS])
def test_plugin_license_matches_root(plugin: Path) -> None:
    copy = plugin / "LICENSE"
    assert copy.is_file(), f"{copy} is missing: copy LICENSE from the repository root"
    assert copy.read_bytes() == (REPO / "LICENSE").read_bytes(), (
        f"{copy} differs from LICENSE at the repository root: copy it again"
    )
