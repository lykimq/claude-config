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
BUILT = {listing.name: build_market.build_listing(listing) for listing in LISTINGS}
GLUED_SENTENCES = re.compile(r"[a-z`)]\.[A-Z][a-z]")
NAMES = [item.name for item in LISTINGS]


@pytest.mark.parametrize("listing", LISTINGS, ids=NAMES)
def test_listing_has_one_skill_file_per_skill_and_no_glued_sentences(listing) -> None:
    files = BUILT[listing.name]
    skill_files = [name for name in files if name.endswith("/SKILL.md")]
    assert len(skill_files) == len(listing.skills), (
        f"{listing.name}: SKILL.md files {skill_files}"
    )
    for name, data in files.items():
        glued = GLUED_SENTENCES.search(data.decode())
        assert glued is None, (
            f"{name} has two sentences run together: {glued.group(0)!r}"
        )


@pytest.mark.parametrize("listing", LISTINGS, ids=NAMES)
def test_listing_names_no_slash_command_it_does_not_hold(listing) -> None:
    held = {build_market.split_ref(ref)[1] for ref in listing.skills}
    sold = {build_market.split_ref(ref)[1] for item in LISTINGS for ref in item.skills}
    for name, data in BUILT[listing.name].items():
        for command in re.findall(r"(?<![\w/`.-])/([a-z][a-z-]+)", data.decode()):
            assert command not in sold - held, (
                f"{name} points at /{command}, not in {listing.name}"
            )


def test_copied_skill_brings_the_files_it_names() -> None:
    files = BUILT["verify-before-handoff"]
    assert "verify-change/references/doc-style/doc-style.md" in files
    assert "verify-change/references/doc-style/results.md" in files


def test_plugin_only_markers_out_of_order_are_reported() -> None:
    problems: list[str] = []
    skill_dir = build_market.PLUGINS / "verify" / "skills" / "speedup"
    build = build_market.SkillBuild(LISTINGS[0], skill_dir, problems)
    build.drop_plugin_only(
        "a <!-- /plugin-only --> b <!-- plugin-only --> c", skill_dir / "SKILL.md"
    )
    assert any("no partner" in problem for problem in problems), problems


def test_missing_agent_stops_the_build_and_names_it() -> None:
    without_agents = build_market.Listing("broken", ("verify:speedup",), ())
    with pytest.raises(SystemExit, match="perf-auditor"):
        build_market.build_listing(without_agents)
