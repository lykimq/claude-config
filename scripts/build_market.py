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
# Other fields, such as argument-hint, belong to Claude Code and are not in the standard.
STANDARD_FIELDS = ("name", "description")
# The frontmatter reader takes one line per field, so a YAML block header has no text.
BLOCK_SCALAR = re.compile(r"[|>][+-]?\d*[+-]?")

PLUGIN_NAMES = "|".join(
    sorted(
        re.escape(m.parent.parent.name)
        for m in PLUGINS.glob("*/.claude-plugin/plugin.json")
    )
)
REF = re.compile(rf"(?<![\w-])(/?)({PLUGIN_NAMES}):([a-z][a-z-]*)")
PLUGIN_ONLY_OPEN = "<!-- plugin-only -->"
PLUGIN_ONLY_CLOSE = "<!-- /plugin-only -->"
# The body may not hold another opener, so a nested block leaves its first opener unpaired.
PLUGIN_ONLY = re.compile(
    f"{PLUGIN_ONLY_OPEN}(?:(?!{PLUGIN_ONLY_OPEN}).)*?{PLUGIN_ONLY_CLOSE}", re.DOTALL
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


def split_ref(ref: str) -> tuple[str, str]:
    plugin, name = ref.split(":")
    return plugin, name


def skill_dir(ref: str) -> Path:
    plugin, name = split_ref(ref)
    return PLUGINS / plugin / "skills" / name


def agent_file(ref: str) -> Path:
    plugin, name = split_ref(ref)
    return PLUGINS / plugin / "agents" / f"{name}.md"


def split_frontmatter(text: str, source: Path) -> tuple[dict[str, str], str]:
    """Return the frontmatter fields and the body, with the frontmatter lines blanked
    so that line numbers in the body match the file."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise SystemExit(f"{source}: no frontmatter at the top of the file")
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and not line[0].isspace():
            fields[key.strip()] = value.strip()
    return fields, "\n" * match.group(0).count("\n") + text[match.end() :]


def standard_frontmatter(text: str, source: Path) -> str:
    """Return a SKILL.md with only the fields of the Agent Skills standard."""
    fields, body = split_frontmatter(text, source)
    for key in STANDARD_FIELDS:
        value = fields.get(key, "")
        if not value or BLOCK_SCALAR.fullmatch(value):
            raise SystemExit(f"{source}: {key!r} needs a value on its own line")
    header = "".join(f"{key}: {fields[key]}\n" for key in STANDARD_FIELDS)
    body = body.lstrip("\n")
    return f"---\n{header}---\n\n{body}"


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
        line = text.count("\n", 0, offset) + 1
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

    def drop_plugin_only(self, text: str, source: Path) -> str:
        # Keep the newlines so the line numbers in problem messages stay true.
        text = PLUGIN_ONLY.sub(lambda m: "\n" * m.group(0).count("\n"), text)
        # A marker left after pairing is nested, out of order or without a partner.
        stray = re.search(f"{PLUGIN_ONLY_OPEN}|{PLUGIN_ONLY_CLOSE}", text)
        if stray:
            message = f"{stray.group(0)!r} is nested or has no partner"
            self.problem(source, text, stray.start(), message)
        return text

    def rewrite(self, text: str, source: Path) -> str:
        text = self.drop_plugin_only(text, source)
        plugin = source.relative_to(PLUGINS).parts[0]
        text = ROOT_PATH.sub(lambda m: self.swap_path(m, plugin, source), text)
        text = REF.sub(lambda m: self.swap_ref(m, source), text)
        for found in FORBIDDEN.finditer(text):
            message = (
                f"{found.group(0)!r} exists only on the author's machine or in a plugin"
            )
            self.problem(source, text, found.start(), message)
        return text

    def swap_ref(self, match: re.Match[str], source: Path) -> str:
        slash, ref_plugin, name = match.groups()
        ref = f"{ref_plugin}:{name}"
        if ref in self.listing.skills:
            return f"{slash}{name}"
        if ref in self.listing.agents:
            self.agents.add(ref)
            return name
        message = f"{match.group(0)!r} is a skill or agent that this ZIP does not hold"
        self.problem(source, match.string, match.start(), message)
        return match.group(0)

    def swap_path(self, match: re.Match[str], plugin: str, source: Path) -> str:
        skill, rel = match.groups()
        if f"{plugin}:{skill}" in self.listing.skills:
            return f"../{skill}/{rel}"
        if not (PLUGINS / plugin / "skills" / skill / rel).is_file():
            message = f"{match.group(0)!r} points at a missing file"
            self.problem(source, match.string, match.start(), message)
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
        if text is None:
            return shared
        if is_guide:
            _, text = split_frontmatter(text, target)
            self.copy_siblings(plugin, skill, target)
        self.files[shared] = self.rewrite(text, target).lstrip("\n").encode()
        return shared

    def copy_siblings(self, plugin: str, skill: str, guide: Path) -> None:
        skill_root = guide.parent
        for sibling in sorted(skill_root.rglob("*")):
            if sibling == guide or not sibling.is_file():
                continue
            if sibling.name == "SKILL.md":
                self.problems.append(
                    f"{sibling.relative_to(REPO)}: a second SKILL.md would count as an extra skill"
                )
            else:
                _ = self.copy_shared(
                    plugin, skill, str(sibling.relative_to(skill_root))
                )

    def add_agent(self, ref: str) -> None:
        source = agent_file(ref)
        fields, body = split_frontmatter(source.read_text(), source)
        for key in ("name", "tools"):
            if not fields.get(key):
                self.problems.append(
                    f"{source.relative_to(REPO)}: no {key!r} line in the frontmatter"
                )
        rewritten = self.rewrite(body, source).lstrip()
        brief = f"# {fields.get('name', ref)}\n\nAllowed tools: {fields.get('tools', '')}\n\n{rewritten}"
        self.files[f"references/agents/{split_ref(ref)[1]}.md"] = brief.encode()

    def build(self) -> dict[str, bytes]:
        for path in sorted(self.source_dir.rglob("*")):
            text = self.read_shippable(path) if path.is_file() else None
            if text is not None:
                rel = str(path.relative_to(self.source_dir))
                text = self.rewrite(text, path)
                if rel == "SKILL.md":
                    text = standard_frontmatter(text, path)
                self.files[rel] = text.encode()
        added: set[str] = set()
        while pending := self.agents - added:
            ref = min(pending)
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


def remove_stale_zips(listing_names: set[str]) -> list[Path]:
    """Delete the ZIPs in dist/ that no listing builds, and return them."""
    stale = [
        path for path in sorted(DIST.glob("*.zip")) if path.stem not in listing_names
    ]
    for path in stale:
        path.unlink()
    return stale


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
    if not argv:
        for stale in remove_stale_zips(set(by_name)):
            print(f"removed {stale.relative_to(REPO)}: not a listing")


if __name__ == "__main__":
    main(sys.argv[1:])
