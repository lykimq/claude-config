# git-safety

git-safety stops Claude from pushing or rewriting history. A rule in `CLAUDE.md` can only ask; a hook can refuse. The hook, `hooks/git_safety.py`, runs before every command of the Bash and Monitor tools (Monitor streams the output of a background process) and denies it when any git call in it is one of:

- `git push`, `merge`, `rebase`, `reset` or `tag`, with any options;
- `git commit` with `--amend`, `--no-verify` or `-n`, `--author`, `--all` or `-a`;
- `git add` with `-A`, `--all`, `--no-ignore-removal`, `-u` or `--update`;
- `git commit` with `-c core.hooksPath=...` or `--config-env=core.hooksPath=...` (it can point git at an empty hooks folder, which skips hooks as `--no-verify` does);
- `git add` or `git commit` with a path that is any of:
  - one that covers a whole tree once normalised (`.`, `./`, `*`, `./*`, `/`, `..`, `../..`, `src/..`, `../repo` from inside `repo`);
  - the directory git runs in or a folder above it (absolute, or starting with `~`, `$HOME` or `$PWD`; the directory is the session's, changed by `cd dir &&` and `git -C dir`);
  - one starting with `:` (`:/`, `:!x`).

`git stage` counts as `git add`.

It finds the call and the option in any position:

- after `cd x &&`, `;`, `|`, a new line (lines joined with a trailing `\` count as one), or a redirection (`2>&1`);
- after the options git takes before the subcommand (`git -C dir push`);
- inside `$(...)`, backticks (nested ones too), `<(...)`, `>(...)` and `eval`;
- in a script given to a shell with `-c`, as a heredoc or as a here-string (`bash -euo pipefail -c '...'`, `bash <<'EOF'`, `bash <<< '...'`, `fish -c`, `script -c`);
- with the shell or `eval` after `VAR=1` or a shell keyword (`KEYWORDS` in the hook: `do`, `then`, `if`, `{` ...), or as the first shell or `eval` after a launcher (`WRAPPERS`: `sudo`, `env`, `xargs`, `timeout`, `find`, `uv`, `uvx` ...);
- in bundled short options (`-nm`, `-am`) and in long options shortened to a prefix of at least 4 characters counting the two dashes (`--am`).

Any other heredoc body (the lines between `<<EOF` and `EOF`) is not read as commands, so a commit message may name these commands; with an unquoted `<<EOF` its `$(...)` and backticks are still checked, since the shell runs them. The hook reads words, not what git will do, so `echo git push` is denied too.

The hook asks you, instead of denying, when it cannot see enough: a command it cannot parse (unbalanced quotes, a heredoc with no end line), a shell run directly (not through a launcher) that reads its script from stdin (`echo ... | bash`, `bash < file`), a path for `git add` or `git commit` that a substitution may turn into a whole tree (`git add $(git diff --name-only)`; `"$(pwd)/src/a.py"` is fine), and any error the hook raises while checking. A hook that times out (20 s) or cannot start lets the command run.

What it does not catch: git aliases, scripts that call git (including `bash script.sh`), commands built from variables (`g=git; $g push`), git subcommands not listed above (`pull`, `branch -f`, `update-ref`), the GitHub CLI (`gh pr merge` and `gh repo` commands can publish or merge), `core.hooksPath` set any other way than `-c` or `--config-env` on `git commit` (for example `git config`, `GIT_CONFIG_*`, or `-c` on `cherry-pick`), and identity changes through `-c user.*` or `GIT_AUTHOR_*`. Those are left to the rules in the starter `CLAUDE.md` (see [Starter](../../README.md#starter)). The deny rules in the starter `settings.json` stay as a second layer; a rule such as `Bash(git commit --amend*)` matches only a command that starts with that text, so `git commit -m x --amend` passes it.

Tests (only in a clone of the repository, not in a marketplace install): from the repository root, `python3 -I -B -m pytest -p no:cacheprovider tests/` (needs pytest) checks that sample commands are denied, allowed or put to you as a question.
