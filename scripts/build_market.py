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
PLUGIN_ONLY = re.compile(
    r"^<!-- plugin-only -->\n.*?^<!-- /plugin-only -->\n|<!-- plugin-only -->.*?<!-- /plugin-only -->",
    re.DOTALL | re.MULTILINE,
)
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
SOLD_SKILLS = {skill for listing in LISTINGS for skill in listing.skills}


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

    def problem(self, source: Path, text: str, offset: int, message: str) -> None:
        self.problems.append(
            f"{source.relative_to(REPO)}:{line_of(text, offset)}: {message}"
        )

    def rewrite(self, text: str, source: Path) -> str:
        text = PLUGIN_ONLY.sub("", text)
        plugin = source.relative_to(PLUGINS).parts[0]

        def swap_ref(match: re.Match[str]) -> str:
            slash, ref_plugin, name = match.groups()
            ref = f"{ref_plugin}:{name}"
            if ref in SOLD_SKILLS:
                return f"{slash}{name}"
            if ref in self.listing.agents:
                self.agents.add(ref)
                return name
            self.problem(
                source, text, match.start(), f"{match.group(0)!r} is not in a listing"
            )
            return match.group(0)

        def swap_path(match: re.Match[str]) -> str:
            skill, rel = match.groups()
            if f"{plugin}:{skill}" in self.listing.skills:
                return f"../{skill}/{rel}"
            target = PLUGINS / plugin / "skills" / skill / rel
            if not target.is_file():
                self.problem(
                    source,
                    text,
                    match.start(),
                    f"{match.group(0)!r} points at a missing file",
                )
                return match.group(0)
            # A nested SKILL.md would make the marketplace count an extra skill in the pack.
            shared = (
                f"references/{skill}.md"
                if target.name == "SKILL.md"
                else f"references/{target.name}"
            )
            if shared not in self.files:
                self.files[shared] = b""
                self.files[shared] = self.rewrite(target.read_text(), target).encode()
            return shared

        text = ROOT_PATH.sub(swap_path, text)
        text = REF.sub(swap_ref, text)
        for found in FORBIDDEN.finditer(text):
            self.problem(
                source,
                text,
                found.start(),
                f"{found.group(0)!r} exists only on the author's machine or in a plugin",
            )
        return text

    def add_agent(self, ref: str) -> None:
        source = agent_file(ref)
        fields, body = split_frontmatter(source.read_text(), source)
        tools = fields.get("tools", "")
        if not tools:
            self.problems.append(
                f"{source.relative_to(REPO)}: no 'tools' line, so the brief cannot state what the agent may use"
            )
        brief = f"# {fields['name']}\n\nAllowed tools: {tools}\n\n{self.rewrite(body, source).lstrip()}"
        self.files[f"references/agents/{ref.split(':')[1]}.md"] = brief.encode()

    def build(self) -> dict[str, bytes]:
        for path in sorted(self.source_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.source_dir)
            if path.suffix == ".sh" or "timer" in rel.parts:
                self.problems.append(
                    f"{path.relative_to(REPO)}: scripts and timers do not ship in a listing"
                )
                continue
            try:
                text = path.read_text()
            except UnicodeDecodeError:
                self.problems.append(f"{path.relative_to(REPO)}: not UTF-8 text")
                continue
            self.files[str(rel)] = self.rewrite(text, path).encode()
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
            f"listing {listing.name!r} cannot be built:\n  " + "\n  ".join(problems)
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
