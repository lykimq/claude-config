"""The marketplace ZIPs hold only what a skill listing may carry, and a missing agent stops the build."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "build_market", REPO / "scripts" / "build_market.py"
)
assert spec and spec.loader
build_market = importlib.util.module_from_spec(spec)
sys.modules["build_market"] = build_market
spec.loader.exec_module(build_market)

LISTINGS = build_market.LISTINGS
GLUED_SENTENCES = re.compile(r"[a-z`)]\.[A-Z][a-z]")
BUILD_TOOL_PLUGIN = re.compile(r"Gradle plugin|gradle-pitest-plugin")
LEFTOVER = re.compile(
    r"plugin-only|\$\{CLAUDE_|~/\.claude|\b(plugin|hook)s?\b", re.IGNORECASE
)


@pytest.mark.parametrize("listing", LISTINGS, ids=[item.name for item in LISTINGS])
def test_listing_has_one_skill_file_per_skill_and_no_plugin_text(listing) -> None:
    files = build_market.build_listing(listing)
    skill_files = [name for name in files if name.endswith("/SKILL.md")]
    assert len(skill_files) == len(listing.skills), (
        f"{listing.name}: SKILL.md files {skill_files}"
    )
    for name, data in files.items():
        text = BUILD_TOOL_PLUGIN.sub("", data.decode())
        leftover = LEFTOVER.search(text)
        assert leftover is None, f"{name} still says {leftover.group(0)!r}"
        glued = GLUED_SENTENCES.search(text)
        assert glued is None, (
            f"{name} has two sentences run together: {glued.group(0)!r}"
        )


@pytest.mark.parametrize("listing", LISTINGS, ids=[item.name for item in LISTINGS])
def test_listing_names_no_slash_command_it_does_not_hold(listing) -> None:
    held = {ref.split(":")[1] for ref in listing.skills}
    sold = {ref.split(":")[1] for item in LISTINGS for ref in item.skills}
    for name, data in build_market.build_listing(listing).items():
        for command in re.findall(r"(?<![\w/`.-])/([a-z][a-z-]+)", data.decode()):
            assert command not in sold - held, (
                f"{name} points at /{command}, not in {listing.name}"
            )


def test_copied_skill_brings_the_files_it_names() -> None:
    files = build_market.build_listing(
        next(item for item in LISTINGS if item.name == "verify-before-handoff")
    )
    guide = "verify-change/references/doc-style/doc-style.md"
    assert guide in files
    assert "verify-change/references/doc-style/results.md" in files


def test_missing_agent_stops_the_build_and_names_it() -> None:
    without_agents = build_market.Listing("broken", ("verify:speedup",), ())
    with pytest.raises(SystemExit, match="perf-auditor"):
        build_market.build_listing(without_agents)


def test_plugin_only_markers_out_of_order_are_reported() -> None:
    problems: list[str] = []
    skill_dir = build_market.PLUGINS / "verify" / "skills" / "speedup"
    build = build_market.SkillBuild(LISTINGS[0], skill_dir, problems)
    build.drop_plugin_only(
        "a <!-- /plugin-only --> b <!-- plugin-only --> c", skill_dir / "SKILL.md", 1
    )
    assert any("no partner" in problem for problem in problems), problems
