"""The marketplace ZIPs hold only what a skill listing may carry, and a missing agent stops the build."""

import functools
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
built = functools.cache(
    lambda name: build_market.build_listing(next(i for i in LISTINGS if i.name == name))
)
GLUED_SENTENCES = re.compile(r"[a-z`)]\.[A-Z][a-z]")
NAMES = [item.name for item in LISTINGS]


@pytest.mark.parametrize("listing", LISTINGS, ids=NAMES)
def test_listing_has_one_skill_file_per_skill_and_no_glued_sentences(listing) -> None:
    files = built(listing.name)
    skill_files = [name for name in files if name.endswith("/SKILL.md")]
    assert len(skill_files) == len(listing.skills), (
        f"{listing.name}: SKILL.md files {skill_files}"
    )
    for name, data in files.items():
        assert b"plugin-only" not in data, f"{name} still holds a plugin-only marker"
        glued = GLUED_SENTENCES.search(data.decode())
        assert glued is None, (
            f"{name} has two sentences run together: {glued.group(0)!r}"
        )


@pytest.mark.parametrize("listing", LISTINGS, ids=NAMES)
def test_listing_names_no_slash_command_it_does_not_hold(listing) -> None:
    held = {build_market.split_ref(ref)[1] for ref in listing.skills}
    sold = {build_market.split_ref(ref)[1] for item in LISTINGS for ref in item.skills}
    for name, data in built(listing.name).items():
        for command in re.findall(r"(?<![\w/`.-])/([a-z][a-z-]+)", data.decode()):
            assert command not in sold - held, (
                f"{name} points at /{command}, not in {listing.name}"
            )


def test_copied_skill_brings_the_files_it_names() -> None:
    files = built("verify-before-handoff")
    assert "verify-change/references/doc-style/doc-style.md" in files
    assert "verify-change/references/doc-style/results.md" in files


@pytest.mark.parametrize(
    "text",
    [
        "a <!-- /plugin-only --> b <!-- plugin-only --> c",
        "a <!-- plugin-only --> b <!-- plugin-only --> c <!-- /plugin-only --> d",
        "a <!-- plugin-only --> b",
    ],
    ids=["out-of-order", "nested", "never-closed"],
)
def test_plugin_only_markers_that_do_not_pair_are_reported(text: str) -> None:
    problems: list[str] = []
    skill_dir = build_market.PLUGINS / "verify" / "skills" / "speedup"
    build = build_market.SkillBuild(LISTINGS[0], skill_dir, problems)
    build.drop_plugin_only(text, skill_dir / "SKILL.md")
    assert any("no partner" in problem for problem in problems), problems


@pytest.mark.parametrize("listing", LISTINGS, ids=NAMES)
def test_skill_frontmatter_holds_only_standard_fields(listing) -> None:
    for name, data in built(listing.name).items():
        if name.endswith("/SKILL.md"):
            header = data.decode().split("---\n")[1]
            keys = [line.split(":")[0] for line in header.splitlines()]
            assert keys == list(build_market.STANDARD_FIELDS), f"{name}: {keys}"


@pytest.mark.parametrize(
    "header",
    [
        "name: x",
        "name: x\ndescription:",
        "name: x\ndescription: >\n  folded text",
        "name: x\ndescription: >+\n  keep text",
    ],
    ids=["missing", "empty", "folded", "folded-keep"],
)
def test_skill_without_a_one_line_description_stops_the_build(header: str) -> None:
    with pytest.raises(SystemExit, match="SKILL.md.*'description'"):
        build_market.standard_frontmatter(
            f"---\n{header}\n---\nbody\n", Path("SKILL.md")
        )


def test_indented_line_in_frontmatter_does_not_replace_a_field() -> None:
    text = "---\nname: x\ndescription: real\n  description: other\n---\nbody\n"
    fields, _ = build_market.split_frontmatter(text, Path("SKILL.md"))
    assert fields["description"] == "real"


def test_only_zips_that_no_listing_builds_are_removed(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(build_market, "DIST", tmp_path)
    for name in ("doc-style.zip", "old-name.zip", "notes.txt"):
        (tmp_path / name).touch()
    removed = build_market.remove_stale_zips({"doc-style"})
    assert [path.name for path in removed] == ["old-name.zip"]
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "doc-style.zip",
        "notes.txt",
    ]


def test_missing_agent_stops_the_build_and_names_it() -> None:
    without_agents = build_market.Listing("broken", ("verify:speedup",), ())
    with pytest.raises(SystemExit, match="perf-auditor"):
        build_market.build_listing(without_agents)
