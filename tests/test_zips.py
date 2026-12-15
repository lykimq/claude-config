"""The skill ZIPs hold only what a plain skill may carry, and a missing agent stops the build."""

import functools
import importlib.util
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "build_zips", REPO / "scripts" / "build_zips.py"
)
assert spec and spec.loader
build_zips = importlib.util.module_from_spec(spec)
sys.modules["build_zips"] = build_zips
spec.loader.exec_module(build_zips)

PACKAGES = build_zips.PACKAGES
built = functools.cache(
    lambda name: build_zips.build_package(next(i for i in PACKAGES if i.name == name))
)
GLUED_SENTENCES = re.compile(r"[a-z`)]\.[A-Z][a-z]")
NAMES = [item.name for item in PACKAGES]
# A buyer's agent may have none of these, so each mention names what to use instead.
FALLBACKS = {
    "CLAUDE.md": ("AGENTS.md",),
    "scratchpad": ("in Claude Code",),
    "Edit tool": ("in Claude Code",),
    "Plan mode": ("in Claude Code", "where the agent has one"),
    "Read tool": ("in Claude Code",),
    ".claude/": ("in Claude Code",),
}
# A paragraph is one line, so the fallback must follow each mention, not sit anywhere on it.
FALLBACK_WINDOW = 60


@pytest.mark.parametrize("package", PACKAGES, ids=NAMES)
def test_package_has_one_skill_file_per_skill_and_no_glued_sentences(package) -> None:
    files = built(package.name)
    skill_files = [name for name in files if name.endswith("/SKILL.md")]
    assert len(skill_files) == len(package.skills), (
        f"{package.name}: SKILL.md files {skill_files}"
    )
    for name, data in files.items():
        assert b"plugin-only" not in data, f"{name} still holds a plugin-only marker"
        glued = GLUED_SENTENCES.search(data.decode()) if name.endswith(".md") else None
        assert glued is None, (
            f"{name} has two sentences run together: {glued.group(0)!r}"
        )


@pytest.mark.parametrize("package", PACKAGES, ids=NAMES)
def test_package_names_no_slash_command_it_does_not_hold(package) -> None:
    held = {build_zips.split_ref(ref)[1] for ref in package.skills}
    sold = {build_zips.split_ref(ref)[1] for item in PACKAGES for ref in item.skills}
    for name, data in built(package.name).items():
        for command in re.findall(r"(?<![\w/`.-])/([a-z][a-z-]+)", data.decode()):
            assert command not in sold - held, (
                f"{name} points at /{command}, not in {package.name}"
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
    skill_dir = build_zips.PLUGINS / "verify" / "skills" / "speedup"
    build = build_zips.SkillBuild(PACKAGES[0], skill_dir, problems)
    build.drop_plugin_only(text, skill_dir / "SKILL.md")
    assert any("no partner" in problem for problem in problems), problems


@pytest.mark.parametrize("package", PACKAGES, ids=NAMES)
def test_skill_frontmatter_holds_only_standard_fields(package) -> None:
    for name, data in built(package.name).items():
        if name.endswith("/SKILL.md"):
            header = data.decode().split("---\n")[1]
            keys = [line.split(":")[0] for line in header.splitlines()]
            assert keys == list(build_zips.STANDARD_FIELDS), f"{name}: {keys}"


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
        build_zips.standard_frontmatter(f"---\n{header}\n---\nbody\n", Path("SKILL.md"))


def test_indented_line_in_frontmatter_does_not_replace_a_field() -> None:
    text = "---\nname: x\ndescription: real\n  description: other\n---\nbody\n"
    fields, _ = build_zips.split_frontmatter(text, Path("SKILL.md"))
    assert fields["description"] == "real"


def test_missing_agent_stops_the_build_and_names_it() -> None:
    without_agents = build_zips.Package("broken", ("verify:speedup",), ())
    with pytest.raises(SystemExit, match="perf-auditor"):
        build_zips.build_package(without_agents)


def test_verify_change_ships_a_fallback_for_each_built_in_command() -> None:
    files = built("verify-before-handoff")
    for name in (
        "references/agents/code-auditor.md",
        "references/agents/security-auditor.md",
        "correctness-review.md",
        "code-rules.md",
    ):
        assert f"verify-change/{name}" in files, name


def test_harden_ships_the_code_rules_it_names() -> None:
    assert "harden/code-rules.md" in built("verify-before-handoff")


@pytest.mark.parametrize("package", PACKAGES, ids=NAMES)
def test_each_claude_code_term_is_followed_by_its_fallback(package) -> None:
    for name, data in built(package.name).items():
        text = data.decode()
        for term, fallbacks in FALLBACKS.items():
            for found in re.finditer(re.escape(term), text):
                after = text[found.start() : found.end() + FALLBACK_WINDOW]
                line = text.count("\n", 0, found.start()) + 1
                assert any(f in after for f in fallbacks), (
                    f"{name}:{line} names {term} with no fallback after it: {after!r}"
                )


def test_missing_extra_file_stops_the_build_and_names_it() -> None:
    extra = build_zips.ExtraFile("rules/none.md", "verify:speedup", "none.md")
    package = build_zips.Package(
        "broken", ("verify:speedup",), ("auditors:perf-auditor",), (extra,)
    )
    with pytest.raises(SystemExit, match="rules/none.md"):
        build_zips.build_package(package)


def test_android_ui_zip_holds_its_script_and_no_bytecode() -> None:
    files = built("android-ui")
    assert sorted(files) == ["android-ui/SKILL.md", "android-ui/ui.py"]
    assert "${CLAUDE_SKILL_DIR}/ui.py" in files["android-ui/SKILL.md"].decode()
