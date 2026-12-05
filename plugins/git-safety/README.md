# git-safety

git-safety stops Claude from deleting work, rewriting or publishing history, and changing who commits, through `git` and `gh` calls. A rule in `CLAUDE.md` can only ask; a hook can refuse. The hook, `hooks/git_safety.py`, runs before every command of the Bash and Monitor tools (Monitor streams the output of a background process) and gives each `git` and `gh` call in it one of three outcomes:

- passed: a call on its list of safe forms is left alone, and your own permission rules decide whether it runs or prompts;
- denied: a call that deletes work, rewrites or publishes history, or changes who commits is refused;
- asked: any other call, such as an alias (`git myalias`), a git plugin (`git lfs`), `git remote add` or `gh issue create`, waits for your yes.

Install it with `/plugin install git-safety@checked-work`; it needs Python 3.10 or later as `python3` on the `PATH`.

## Denied

- `git push`, `pull`, `merge`, `rebase`, `reset`, `tag`, `cherry-pick`, `revert`, `am`, `checkout`, `clean`, `gc`, `prune`, `repack`, `maintenance`, `update-ref`, `symbolic-ref`, `filter-branch`, `filter-repo`, `replace` and `notes`, with any options. `checkout` is denied because it can discard a file's edits; use `git switch` to change branches;
- `git commit` with `--amend`, `--no-verify` or `-n`, `--author`, `--all` or `-a`, and with `-C` or `-c` (reuse a commit's message), `--reuse-message` or `--reedit-message` unless `--reset-author` is given and not undone by a later `--no-reset-author` (reusing another commit's message copies its author);
- `git add` with `-A`, `--all`, `--no-ignore-removal`, `-u` or `--update`; `git rm` with `-f` or `--force`; `git mv` with `-f` or `--force`;
- `git branch` that deletes, renames, copies, forces or changes the upstream (`-d`, `-D`, `-m`, `-M`, `-c`, `-C`, `-f`, `-u`, `--unset-upstream`, `--edit-description`); `git switch` with `-C`, `-f`, `--discard-changes` or `--orphan`;
- `git stash drop`, `clear`, `pop` and `branch` (each removes a stash entry); `git reflog expire`, `delete`, `drop` and `write`;
- `git restore` without `--staged`, or with `--worktree` (both discard edits in the working tree);
- `git fetch` with `--prune` or `-p`, `--prune-tags` or `-P`, `--force` or `-f`, `--update-head-ok` or `-u`, `--upload-pack`, `--refmap` or a refspec starting with `+` (a refspec with an explicit destination, `src:dst`, and `--stdin`, which reads refspecs the hook cannot see, ask);
- `git worktree add -B` and `git worktree remove --force` (or `-f`);
- `git config` that writes any key (`set`, `unset`, `--add`, `--unset*`, `--replace-all`, `--rename-section`, `--remove-section`, `--edit`, a key with a value); reads such as `git config user.name` and `git config --list` pass;
- `git submodule foreach` whose command holds a denied call; other `foreach` commands ask;
- `-c` or `--config-env` before the subcommand (also attached, `-cuser.email=x`) that sets a key changing who commits or which hooks run: `user.*`, `author.*`, `committer.*`, `alias.*`, `include.*`, `includeIf.*`, `core.hooksPath`, `core.worktree`;
- `-c` or `--config-env` that sets a key making git start a program: `credential.*`, `protocol.*`, `gpg.*`, `pager.*`, `filter.*`, `core.fsmonitor`, `core.sshCommand`, `core.pager`, `core.editor`, `core.gitProxy`, `core.askPass`, `core.alternateRefsCommand`, `sequence.editor`, `diff.external`, `interactive.diffFilter`, `uploadpack.packObjectsHook`, or any key ending in `.uploadpack`, `.receivepack`, `.command`, `.driver`, `.textconv`, `.helper` or `.cmd`. Use `git --no-pager` instead of `-c core.pager=cat`;
- `-c` or `--config-env` that sets `gc.pruneExpire`, `gc.reflogExpire*`, `gc.worktreePruneExpire`, `gc.rerere*` or `maintenance.*`, since the auto gc an allowed `git commit` runs could then prune unreachable commits (`-c gc.auto=0` passes); and `fetch.prune*`, `remote.<name>.prune`, `remote.<name>.pruneTags`, `remote.<name>.fetch` and `remote.<name>.mirror`, which make an allowed `git fetch` delete or force refs;
- `--exec-path=<dir>`, `--git-dir` and `--work-tree` before the subcommand;
- `GIT_AUTHOR_*`, `GIT_COMMITTER_*`, `GIT_CONFIG*`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_EXEC_PATH`, `GIT_EXTERNAL_DIFF`, `GIT_SSH*`, `GIT_EDITOR`, `GIT_SEQUENCE_EDITOR`, `GIT_ASKPASS`, `GIT_PAGER`, `GIT_PROXY_COMMAND`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES` set (`=` or `+=`) before a command or after a launcher (`env`, `sudo`, `timeout 5 env`), or named with `export`, `declare`, `local` and the like (`declare -p`, which only prints, and `export -n`, which takes a variable out of the environment, pass; `export -p X` still exports X and is denied). `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM` leave config out, so git runs without your `user.*` and `core.hooksPath`: denied for a git call, asked for any other program (`GIT_CONFIG_GLOBAL=/dev/null uv run pytest`); `PAGER`, `EDITOR` or `VISUAL` set for a git call (`PAGER=cat journalctl` and `export PAGER=less` pass);
- `gh pr merge`, `create` (or `new`) and `update-branch`, `gh repo delete`, `archive`, `rename`, `sync` and `edit`, `gh release create` (or `new`), `delete`, `edit` and `upload`, and `gh api` with any method but GET (fields without `-X GET` make it POST) or with `--input`; `gh api graphql`, which always sends POST, asks;
- `git add`, `git commit` or `git rm` with a path that is any of:
  - one that covers a whole tree once normalised (`.`, `./`, `*`, `./*`, `/`, `..`, `../..`, `src/..`, `../repo` from inside `repo`);
  - the directory git runs in or a folder above it (absolute, or starting with `~`, `$HOME` or `$PWD`; the directory is the session's, changed by `cd dir &&` and `git -C dir`);
  - one starting with `:` (`:/`, `:!x`).

## Passed

- read-only git subcommands, listed in `READ_ONLY` in `hooks/git_safety.py` (`status`, `log`, `diff`, `show`, `blame`, `grep`, `rev-parse`, `ls-files` and others). With `--output=<file>`, which overwrites the file, or with `-O`, `--open-files-in-pager` or `--ext-diff`, which start another program, they ask;
- local changes in the forms not denied above: `add`, `commit`, `rm`, `mv`, `switch`, `branch`, `stash`, `restore --staged`, `fetch`, `worktree add|list|prune`, `config` reads, `reflog`, `remote -v|show|get-url`, `submodule status|summary` and `apply --check|--stat|--numstat|--summary`. For example `git commit -m x` passes and `git commit -a` is denied. `git stage` counts as `git add`;
- `gh pr view|list|status|diff|checks`, `issue view|list|status`, `repo view|list`, `run view|list|watch`, `release view|list|download` (`download --clobber`, `-O` or `--output` asks), `auth status`, `help`, `version`, `status`, `search`, and `api` with GET.

## How it reads a command

It finds the call and the option in any position:

- after `cd x &&`, `;`, `|`, a new line (lines joined with a trailing `\` count as one), or a redirection (`2>&1`);
- after quotes are read as bash reads them: `$'\x67it'`, `$'\147it'` and `$'git'` are `git`, `$"git"` is `git`, and a `\` before a new line inside `"..."` joins the lines (`"gi\` then `t"` is `git`);
- after the options git takes before the subcommand (`git -C dir push`);
- inside `$(...)`, backticks (nested ones too), `<(...)`, `>(...)` and `eval`;
- in a script given to a shell with `-c`, as a heredoc or as a here-string (`bash -euo pipefail -c '...'`, `bash -co pipefail '...'`, `bash --rcfile f -c '...'`, `bash <<'EOF'`, `bash <<< '...'`, `fish -c`, `fish --command=`, `script -c` or `--command` anywhere among its words); a shell given several heredocs or here-strings has each body checked;
- with the shell or `eval` after `VAR=1` or a shell keyword (`KEYWORDS` in the hook: `do`, `then`, `if`, `{`, `coproc` ...), or as the first shell or `eval` after a launcher (`WRAPPERS`: `sudo`, `env`, `xargs`, `timeout`, `find`, `uv`, `uvx`, `setsid` ...);
- in the script of `env -S '...'`, with the words after it added as env adds them (`env -S 'git' push` runs `git push`), and of `flock <lock> -c '...'` (also `-iS`, `--split-string=`, `--command=`, and after another launcher);
- in what `watch` runs through `sh -c` (its words after its options, joined; not with `-x`) and in each word of `parallel` that is not an option and holds a blank or `;`, `&`, `|`, since any of them may be the command it runs through a shell;
- in bundled short options (`-nm`, `-am`) and in long options shortened to any prefix (`--am`, `git add --a`), since git takes a unique prefix as the whole option.

Three more rules decide what counts as a call:

- Heredoc bodies: any other heredoc body (the lines between `<<EOF` and `EOF`) is not read as commands, so a commit message may name these commands; with an unquoted `<<EOF` its `$(...)` and backticks are still checked, since the shell runs them.
- Words, not meaning: the hook reads words, not what git will do, so `echo git push` is denied too. A relative path such as `vendor/git` in an argument is a folder, not git; as the program (`tools/git push`), and anywhere as `/usr/bin/git`, `./git`, `../bin/git`, `~/bin/git` or `$HOME/bin/git`, it is git. A program named by a substitution (`$(command -v git) push`) asks.
- Asking: an unknown call asks only when `git` or `gh` is the command's program. That includes the program after launchers, their options and values, and `VAR=x` words (`timeout -s KILL 5 git x`, `sudo -u root git x`, `env LC_ALL=C git x`, `uv run git x`), after the lock file of `flock` (`flock -w 5 /tmp/l git x`), and after each `-exec`, `-execdir`, `-ok` or `-okdir` of `find`, where `VAR=x` words are checked too. So `grep -rn git docs` and `uv run pytest -k git` run without a prompt.

## Asked

Besides unknown calls, the hook asks you when it cannot see enough: a command it cannot parse (unbalanced quotes, a heredoc with no end line), an unquoted brace expansion such as `g{i,}t` or `{a..c}` (one word that bash turns into several; `{}` and `${x,,}` are none), a `gh` call with an option before its group or action (`gh pr -A view merge 1`: an option the hook does not know may take the next word as its value, so the action may be `merge`; a denied action is still denied), a shell run directly (not through a launcher) that reads its script from stdin (`echo ... | bash`, `bash < file`), a path for `git add`, `git commit` or `git rm` that a substitution may turn into a whole tree (`git add $(git diff --name-only)`; `"$(pwd)/src/a.py"` is fine), `--pathspec-from-file` on those three, and any error the hook raises while checking.

## What it does not catch

It guards against mistakes, not a hostile command. It does not see:

- a command that runs while the hook cannot: if `python3` is missing or the hook takes more than 20 s, the command runs unchecked;
- scripts that call git (including `bash script.sh`), and commands `parallel` reads from stdin (`echo 'git push' | parallel`) or splits over several quoted words (`parallel "git -C x" frob ::: a`);
- commands built from variables (`g=git; $g push`);
- what an alias from `~/.gitconfig` runs (the hook asks about it but cannot tell you what it does);
- an unknown git call after a launcher argument the hook does not recognise (`taskset ff git x`, `timeout infinity git x`): a denied call there is still denied, but an unknown one runs without a prompt. Recognised arguments are options, numbers with an optional `s`, `m`, `h` or `d`, hex numbers starting `0x`, `run`, `exec` and `VAR=x` (`LAUNCHER_ARG` in the hook);
- a `GIT_AUTHOR_*` or `GIT_COMMITTER_*` variable already set in the environment Claude starts in, for example from a shell profile.

Those are left to the rules in the starter `CLAUDE.md` (see [Starter](../../README.md#starter)). The deny rules in the starter `settings.json` stay as a second layer; a rule such as `Bash(git commit --amend*)` matches only a command that starts with that text, so `git commit -m x --amend` passes it.

## Tests

Only in a clone of the repository, not in a marketplace install: from the repository root, `python3 -I -B -m pytest -p no:cacheprovider tests/` (needs pytest) checks that sample commands are denied, passed or put to you as a question.
