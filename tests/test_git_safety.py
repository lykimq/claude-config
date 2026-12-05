"""Run the git-safety plugin's hook as Claude Code does, on commands it must deny, pass or ask about."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "plugins" / "git-safety" / "hooks" / "git_safety.py"

DENIED = [
    "git commit -m x --amend",
    "git commit --amend",
    "git commit -m x --no-verify",
    "git commit -nm x",
    "git commit -m x -n",
    "git commit -am x",
    "git commit --amen",
    "git commit -m x --author='A <a@b>'",
    "git commit -m -- --amend",
    "git commit -m x .",
    "git add -A",
    "git add --all",
    "git add -vA",
    "git add -u",
    "git add .",
    "git add .//",
    "git add -- .",
    "git add *",
    "git add **",
    "git -c core.hooksPath=/dev/null commit -m x",
    "git -c CORE.hookspath=/dev/null commit -m x",
    "git --config-env=core.hooksPath=H commit -m x",
    "git add ':!x'",
    "git add ../..",
    "git add ./*",
    "git commit -m x -- src/..",
    "git stage -A",
    "bash <<'EOF'\ngit push\nEOF",
    "sudo -u me bash -c 'git push'",
    'for r in a b; do bash -c "cd $r && git push"; done',
    "FOO=1 bash -c 'git push'",
    "echo x | tee >(git push)",
    "if true; then eval git push; fi",
    "uv run bash -c 'git push'",
    "git add /home/u/repo/",
    'git add "$PWD"',
    "git -C dir push",
    "git -c core.pager=cat push origin main",
    "git --git-dir=.git reset --soft HEAD~1",
    "git commit -m x 2>&1 --amend",
    "git -C d >&2 push",
    "git 2>/dev/null push",
    "cd x && git reset --hard",
    "git status; git merge feature",
    "git status\ngit rebase main",
    "/usr/bin/git tag v1",
    "git -C /repo \\\n  push origin main",
    "echo a#b; git push",
    "bash -c 'git push'",
    "bash -lc 'git push'",
    "fish -c 'git push'",
    "eval git push",
    'echo "$(git push)"',
    "echo `git push`",
    "echo `echo \\`git push\\``",
    "cat <<EOF && git push\nbody\nEOF",
    "cat <<EOF\n$(git rev-parse $(echo HEAD); git push)\nEOF",
    'echo "<<EOF"\ngit push\nEOF\ncat <<EOF\nx\nEOF',
    "# note <<EOF\ngit push\nEOF",
    "# note \\\ngit push",
    "cat <<'EOF'\nfoo\\\nEOF\ngit push",
    "git commit -F <(printf 'Subject') --amend",
    "bash -euo pipefail -c 'git push'",
    "bash <<< 'git push'",
    "find . -name .git -execdir sh -c 'git push' \\;",
    "cd /home/u/other && git add /home/u/other",
    "git -C /home/u/other add /home/u/other",
    "git add ~/repo",
    "git add ../repo/",
]

ALLOWED = [
    "git status",
    "git add src/a.py tests/test_a.py",
    "git commit -m 'Explain why git reset is denied'",
    "git commit -m x -- src/a.py",
    'git commit -m "-n"',
    "git commit --message '-n is gone'",
    "git commit --mess '-n is gone'",
    "git add src/*.py ../docs/a.md",
    'echo bash "it\'s"',
    "bash scripts/check.sh",
    'bash scripts/run.sh "fix git reset docs"',
    'bash -c \'echo "$1"\' _ "it\'s"',
    "sudo apt install zsh",
    "command -v bash",
    "bash --version",
    "./script --flag",
    "cd /home/u/other && git add /home/u/other/a.py",
    "(cd app && make verify) && git add /home/u/repo/app",
    'git add "$(git rev-parse --show-toplevel)/README.md"',
    "tools/script --check",
    "git add /home/u/repo/src/a.py",
    "git commit -m $'Don\\'t push'",
    "git log --oneline -n 5",
    "git log --grep git -- reset",
    "git add a.py\ngit commit -m msg\ngit log -n 1",
    "git status 2>&1 | tail -3",
    "grep -rn 'git push' docs",
    "git commit -F - <<'EOF'\nSubject\n\n- git push and git reset stay denied\nEOF",
    "git commit -F - <<'END-MSG'\nDon't git push\nEND-MSG",
    "git commit -m \"$(cat <<'EOF'\nSubject\n\n- git push stays denied; see 1)\nEOF\n)\"",
]

ASKED = [
    "git commit -m 'x",
    "eval " * 1200 + "git push",
    "((x<<1))\ngit push",
    "echo 'git push' | bash",
    "git add $(git diff --name-only)",
]


def run_hook(command: str) -> dict[str, str]:
    payload = json.dumps(
        {"tool_name": "Bash", "cwd": "/home/u/repo", "tool_input": {"command": command}}
    )
    hook = [sys.executable, "-I", str(HOOK)]
    env = {"HOME": "/home/u"}
    out = subprocess.run(
        hook, input=payload, capture_output=True, text=True, check=True, env=env
    ).stdout
    return json.loads(out)["hookSpecificOutput"] if out.strip() else {}


@pytest.mark.parametrize("command", DENIED)
def test_denied(command: str) -> None:
    assert run_hook(command).get("permissionDecision") == "deny"


@pytest.mark.parametrize("command", ALLOWED)
def test_allowed(command: str) -> None:
    assert run_hook(command) == {}


@pytest.mark.parametrize("command", ASKED, ids=[c[:30] for c in ASKED])
def test_unchecked_asks(command: str) -> None:
    assert run_hook(command).get("permissionDecision") == "ask"
