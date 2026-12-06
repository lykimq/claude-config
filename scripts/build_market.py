#!/usr/bin/env python3
"""Builds the marketplace ZIPs in dist/ from plugins/, which stays the only source.
Marketplaces take skills but not agents or hooks, so agents become briefs in each skill."""

import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import final

REPO = Path(__file__).resolve().parent.parent
PLUGINS = REPO / "plugins"
DIST = REPO / "dist"

MAX_FILES = 100
MAX_BYTES = 5 * 1024 * 1024
FIXED_TIME = (2026, 1, 1, 0, 0, 0)

PLUGIN_NAMES = "auditors|verify|docs|research|delegate|config-audit|interview-me|git-safety|comment-limit"
REF = re.compile(rf"(?<![\w-])(/?)({PLUGIN_NAMES}):([a-z][a-z-]*)")
PLUGIN_ONLY_OPEN = "<!-- plugin-only -->"
PLUGIN_ONLY_CLOSE = "<!-- /plugin-only -->"
PLUGIN_ONLY = re.compile(f"{PLUGIN_ONLY_OPEN}.*?{PLUGIN_ONLY_CLOSE}", re.DOTALL)
ROOT_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/skills/([a-z-]+)/([\w./-]+)")
FORBIDDEN = re.compile(
    r"\$\{CLAUDE_[A-Z_]+\}|~/\.claude|(?<!Gradle )(?<!-)\b[Pp]lugins?\b|\b[Hh]ooks?\b|delegation-consent"
)

BRIEF_NOTE = (
    "## Subagent briefs\n\n"
    "Paths in a brief are relative to this skill's folder. A brief in `references/agents/` is the prompt of one subagent. To use one, start a "
    "subagent with the brief's text plus the task. Each brief lists the tools its agent may "
    "use; a subagent never edits files unless its brief says it may.\n"
)


@dataclass(frozen=True)
class Listing:
    name: str
    skills: tuple[str, ...]
    agents: tuple[str, ...] = ()


LISTINGS = (
    Listing("interview-me", ("interview-me:interview-me",)),
    Listing("doc-style", ("docs:doc-style",), ("docs:verifier",)),
    Listing(
        "verify-before-handoff",
        (
            "verify:verify-change",
            "verify:harden",
            "verify:shrink",
            "verify:speedup",
            "auditors:verify-tools",
        ),
        (
            "auditors:code-auditor",
            "auditors:invariant-finder",
            "auditors:perf-auditor",
            "auditors:test-auditor",
            "docs:doc-reviewer",
            "docs:verifier",
            "verify:commit-planner",
        ),
    ),
    Listing(
        "repo-audit",
        ("auditors:audit", "auditors:verify-tools"),
        (
            "auditors:security-auditor",
            "auditors:design-auditor",
            "auditors:code-auditor",
            "auditors:test-auditor",
            "auditors:docs-auditor",
            "auditors:perf-auditor",
        ),
    ),
)


def split_frontmatter(text: str, source: Path) -> tuple[dict[str, str], str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise SystemExit(f"{source}: no frontmatter at the top of the file")
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields, text[match.end() :]


def skill_dir(ref: str) -> Path:
    plugin, name = ref.split(":")
    return PLUGINS / plugin / "skills" / name


def agent_file(ref: str) -> Path:
    plugin, name = ref.split(":")
    return PLUGINS / plugin / "agents" / f"{name}.md"


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


@final
class SkillBuild:
    """The files of one skill in a ZIP, with the agent briefs and shared files it needs."""

    def __init__(self, listing: Listing, source_dir: Path, problems: list[str]) -> None:
        self.listing = listing
        self.name = source_dir.name
        self.source_dir = source_dir
        self.problems = problems
        self.files: dict[str, bytes] = {}
        self.agents: set[str] = set()

    def problem(
        self, source: Path, text: str, offset: int, message: str, first_line: int
    ) -> None:
        line = line_of(text, offset) + first_line - 1
        self.problems.append(f"{source.relative_to(REPO)}:{line}: {message}")

    def read_shippable(self, path: Path) -> str | None:
        rel = path.relative_to(REPO)
        if path.suffix == ".sh" or "timer" in path.relative_to(PLUGINS).parts:
            self.problems.append(f"{rel}: scripts and timers do not ship in a listing")
            return None
        try:
            return path.read_text()
        except UnicodeDecodeError:
            self.problems.append(f"{rel}: not UTF-8 text")
            return None

    def drop_plugin_only(self, text: str, source: Path, first_line: int) -> str:
        is_open = False
        for marker in re.finditer(f"{PLUGIN_ONLY_OPEN}|{PLUGIN_ONLY_CLOSE}", text):
            if (marker.group(0) == PLUGIN_ONLY_OPEN) == is_open:
                message = f"{marker.group(0)!r} is nested or has no partner"
                self.problem(source, text, marker.start(), message, first_line)
                break
            is_open = not is_open
        else:
            if is_open:
                self.problem(
                    source, text, len(text), "plugin-only is never closed", first_line
                )
        # Keep the newlines so the line numbers in problem messages stay true.
        return PLUGIN_ONLY.sub(lambda m: "\n" * m.group(0).count("\n"), text)

    def rewrite(self, text: str, source: Path, first_line: int = 1) -> str:
        text = self.drop_plugin_only(text, source, first_line)
        plugin = source.relative_to(PLUGINS).parts[0]
        before = text
        text = ROOT_PATH.sub(
            lambda m: self.swap_path(m, plugin, source, before, first_line), before
        )
        before = text
        text = REF.sub(lambda m: self.swap_ref(m, source, before, first_line), before)
        for found in FORBIDDEN.finditer(text):
            self.problem(
                source,
                text,
                found.start(),
                f"{found.group(0)!r} exists only on the author's machine or in a plugin",
                first_line,
            )
        return text

    def swap_ref(
        self, match: re.Match[str], source: Path, text: str, first_line: int
    ) -> str:
        slash, ref_plugin, name = match.groups()
        ref = f"{ref_plugin}:{name}"
        if ref in self.listing.skills:
            return f"{slash}{name}"
        if ref in self.listing.agents:
            self.agents.add(ref)
            return name
        message = f"{match.group(0)!r} is a skill or agent that this ZIP does not hold"
        self.problem(source, text, match.start(), message, first_line)
        return match.group(0)

    def swap_path(
        self,
        match: re.Match[str],
        plugin: str,
        source: Path,
        text: str,
        first_line: int,
    ) -> str:
        skill, rel = match.groups()
        if f"{plugin}:{skill}" in self.listing.skills:
            return f"../{skill}/{rel}"
        target = PLUGINS / plugin / "skills" / skill / rel
        if not target.is_file():
            message = f"{match.group(0)!r} points at a missing file"
            self.problem(source, text, match.start(), message, first_line)
            return match.group(0)
        return self.copy_shared(plugin, skill, rel)

    def copy_shared(self, plugin: str, skill: str, rel: str) -> str:
        """Copy a file of a skill outside the listing into references/, and return its path."""
        skill_root = PLUGINS / plugin / "skills" / skill
        target = skill_root / rel
        is_guide = target.name == "SKILL.md"
        # A nested SKILL.md would make the marketplace count an extra skill in the pack.
        shared = (
            f"references/{skill}/{skill}.md"
            if is_guide
            else f"references/{skill}/{rel}"
        )
        if shared in self.files:
            return shared
        self.files[shared] = b""
        text = self.read_shippable(target)
        if text is not None:
            first_line = 1
            if is_guide:
                _, body = split_frontmatter(text, target)
                first_line = text.count("\n", 0, len(text) - len(body)) + 1
                text = body
                for sibling in sorted(skill_root.rglob("*")):
                    if sibling.name == "SKILL.md" and sibling != target:
                        self.problems.append(
                            f"{sibling.relative_to(REPO)}: a second SKILL.md would count as an extra skill"
                        )
                    elif sibling.is_file() and sibling != target:
                        _ = self.copy_shared(
                            plugin, skill, str(sibling.relative_to(skill_root))
                        )
            self.files[shared] = self.rewrite(text, target, first_line).encode()
        return shared

    def add_agent(self, ref: str) -> None:
        source = agent_file(ref)
        text = source.read_text()
        fields, body = split_frontmatter(text, source)
        for key in ("name", "tools"):
            if not fields.get(key):
                self.problems.append(
                    f"{source.relative_to(REPO)}: no {key!r} line in the frontmatter"
                )
        first_line = text.count("\n", 0, len(text) - len(body)) + 1
        rewritten = self.rewrite(body, source, first_line).lstrip()
        brief = f"# {fields.get('name', ref)}\n\nAllowed tools: {fields.get('tools', '')}\n\n{rewritten}"
        self.files[f"references/agents/{ref.split(':')[1]}.md"] = brief.encode()

    def build(self) -> dict[str, bytes]:
        for path in sorted(self.source_dir.rglob("*")):
            text = self.read_shippable(path) if path.is_file() else None
            if text is not None:
                rel = str(path.relative_to(self.source_dir))
                self.files[rel] = self.rewrite(text, path).encode()
        added: set[str] = set()
        while self.agents - added:
            ref = min(self.agents - added)
            added.add(ref)
            self.add_agent(ref)
        if added:
            self.files["SKILL.md"] = (
                self.files["SKILL.md"].rstrip(b"\n") + b"\n\n" + BRIEF_NOTE.encode()
            )
        return {f"{self.name}/{rel}": data for rel, data in self.files.items()}


def build_listing(listing: Listing) -> dict[str, bytes]:
    problems: list[str] = []
    files: dict[str, bytes] = {}
    for ref in listing.skills:
        source_dir = skill_dir(ref)
        if not (source_dir / "SKILL.md").is_file():
            raise SystemExit(
                f"listing {listing.name!r}: {source_dir.relative_to(REPO)}/SKILL.md does not exist"
            )
        files.update(SkillBuild(listing, source_dir, problems).build())
    if problems:
        raise SystemExit(
            f"listing {listing.name!r} cannot be built:\n  "
            + "\n  ".join(dict.fromkeys(problems))
        )
    if len(files) > MAX_FILES:
        raise SystemExit(
            f"listing {listing.name!r} has {len(files)} files, the limit is {MAX_FILES}"
        )
    size = sum(len(data) for data in files.values())
    if size > MAX_BYTES:
        raise SystemExit(
            f"listing {listing.name!r} is {size} bytes, the limit is {MAX_BYTES}"
        )
    return files


def write_zip(listing: Listing, files: dict[str, bytes]) -> Path:
    DIST.mkdir(exist_ok=True)
    target = DIST / f"{listing.name}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, files[name])
    return target


def main(argv: list[str]) -> None:
    by_name = {listing.name: listing for listing in LISTINGS}
    unknown = [name for name in argv if name not in by_name]
    if unknown:
        raise SystemExit(f"unknown listing {unknown[0]!r}; known: {', '.join(by_name)}")
    for name in argv or list(by_name):
        files = build_listing(by_name[name])
        print(
            f"{write_zip(by_name[name], files).relative_to(REPO)}: {len(files)} files"
        )


if __name__ == "__main__":
    main(sys.argv[1:])
