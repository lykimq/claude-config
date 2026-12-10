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
- `git fetch` with `--prune` or `-p`, `--prune-tags` or `-P`, `--force` or `-f`, `--update-head-ok` or `-u`, `--upload-pack`, `--refmap` or a refspec starting with `+`;
- `git worktree add -B` and `git worktree remove --force` (or `-f`);
- `git config` that writes any key (`set`, `unset`, `--add`, `--unset*`, `--replace-all`, `--rename-section`, `--remove-section`, `--edit`, a key with a value); reads such as `git config user.name` and `git config --list` pass;
- `git submodule foreach` whose command holds a denied call; other `foreach` commands ask;
- `-c` or `--config-env` before the subcommand (also attached, `-cuser.email=x`) that sets a key changing who commits or which hooks run: `user.*`, `author.*`, `committer.*`, `alias.*`, `include.*`, `includeIf.*`, `core.hooksPath`, `core.worktree`;
- `-c` or `--config-env` that sets a key making git start a program: `credential.*`, `protocol.*`, `gpg.*`, `pager.*`, `filter.*`, `core.fsmonitor`, `core.sshCommand`, `core.pager`, `core.editor`, `core.gitProxy`, `core.askPass`, `core.alternateRefsCommand`, `sequence.editor`, `diff.external`, `interactive.diffFilter`, `uploadpack.packObjectsHook`, or any key ending in `.uploadpack`, `.receivepack`, `.command`, `.driver`, `.textconv`, `.helper` or `.cmd`. Use `git --no-pager` instead of `-c core.pager=cat`;
- `-c` or `--config-env` that sets `gc.pruneExpire`, `gc.reflogExpire*`, `gc.worktreePruneExpire`, `gc.rerere*` or `maintenance.*`, since the auto gc an allowed `git commit` runs could then prune unreachable commits (`-c gc.auto=0` passes);
- `-c` or `--config-env` that sets `fetch.prune*`, `remote.<name>.prune`, `remote.<name>.pruneTags`, `remote.<name>.fetch` or `remote.<name>.mirror`, which make an allowed `git fetch` delete or force refs;
- `--exec-path=<dir>`, `--git-dir` and `--work-tree` before the subcommand;
- the variables `GIT_AUTHOR_*`, `GIT_COMMITTER_*`, `GIT_CONFIG*`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_EXEC_PATH`, `GIT_EXTERNAL_DIFF`, `GIT_SSH*`, `GIT_EDITOR`, `GIT_SEQUENCE_EDITOR`, `GIT_ASKPASS`, `GIT_PAGER`, `GIT_PROXY_COMMAND`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY` and `GIT_ALTERNATE_OBJECT_DIRECTORIES`, when any of these sets one:
  - `VAR=x` or `VAR+=x` before a command, after a launcher (a command that runs another, such as `env`, `sudo` or `timeout 5 env`), after an option's value (`env --unset FOO GIT_DIR=x git`), or before a git program that a launcher such as `env` runs after a word the hook does not know (`taskset ff env GIT_DIR=x git`);
  - a builtin that assigns the variable: `read`, `mapfile`, `readarray`, `printf -v`, `wait -p`, `for`, `select`, `getopts`, `let` or `declare -n ref=VAR`, also after `command`, `builtin` or `time`;
  - an expansion that assigns it, found anywhere in the command text, quoted or not: `${VAR:=x}`, arithmetic (`((VAR=1))`, `$((VAR++))`, `$[VAR=1]`) or an fd variable (`exec {VAR}>f`);
  - these two kinds are denied even without `set -a` (which exports every variable a later assignment sets), because the variable may already be exported;
  - `export`, `declare`, `local` and the like naming the variable, with or without a value. `declare -p`, which only prints, and `export -n`, which takes a variable out of the environment, pass; `export -p X` still exports X and is denied;
- `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM`, which make git run without part of its config (your `user.*` and `core.hooksPath` live in the global file), when set for a git call or exported (set for another program they ask, see [Asked](#asked));
- `PAGER`, `EDITOR` or `VISUAL` set for a git call (`PAGER=cat journalctl` and `export PAGER=less` pass);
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
- after quotes are read as bash reads them: `$'\x67it'` and `$'\147it'` are `git` (`\u` and `\U` escapes are decoded too), `$"git"` is `git`, and a `\` before a new line inside `"..."` joins the lines (`"gi\` then `t"` is `git`);
- after the options git takes before the subcommand (`git -C dir push`);
- inside `$(...)`, backticks (nested ones too), `<(...)` and `>(...)`;
- in the text that builtins run (`BUILTIN_SCRIPTS` in the hook), also after `builtin` or `command`: `eval`, `trap '...' SIG`, `mapfile -C '...'` and `readarray -C '...'`, `bind -x '"keys": ...'`, and the value of `alias x='...'` (`source` and `.` are below, `fc` under [Asked](#asked));
- in a script given to a shell; a shell given several heredocs or here-strings has each body checked:
  - bash and other POSIX shells: with `-c` after any options (`bash -euo pipefail -c '...'`, `bash -co pipefail '...'`, `bash --rcfile f -c '...'`), a heredoc (`bash <<'EOF'`) or a here-string (`bash <<< '...'`);
  - a script file that is stdin (`/dev/stdin`, `/dev/fd/N`, `/proc/<pid>/fd/N`), which a heredoc may feed. These spellings of it count too:
    - `~`, `$HOME`, or `..` from the session's directory (`bash ../../../dev/stdin`);
    - a glob in the last part of the path that matches it on disk (`/dev/std?n`, `/dev/std[^x]n`, `[[:lower:]]`); a class such as `[[:punct:]]`, or a glob in a directory part (`/*/stdin`), asks;
    - a name without `/` that a `PATH=` set for the shell finds there (`PATH=/dev bash stdin`);
  - a startup file that is stdin: `--rcfile` or `--init-file`, and `BASH_ENV` or `ENV` set for the command, assigned or exported, also after `builtin` or `command` (`BASH_ENV=/dev/stdin bash -c true <<< '...'`);
  - `find ... -exec bash {}`, checked against the heredoc bodies of the whole `find` command, since `{}` may be `/dev/stdin`;
  - fish: `-c` or `--command`, and `-C` or `--init-command`, which runs before the rest;
  - `script` (which records a shell session): `-c` or `--command` anywhere among its words, or without `-c` a heredoc, which the shell it starts reads;
- in the values of variables bash runs or expands as shell text, as any word of the command: `PROMPT_COMMAND`, `PS0` to `PS4` (`PS4='$(...)' bash -x`), exported functions (`BASH_FUNC_f%%=() { ...; }`) and `BASH_ALIASES[x]=...`;
- in a script given to `.` or `source` as a file that is stdin (`source /dev/stdin <<< '...'`, or a name without `/` found in its `-p` path or a `PATH=`: `source -p /dev stdin`), also after `builtin` or `command`;
- with the shell or `eval` after `VAR=1` or a shell keyword (`KEYWORDS` in the hook: `do`, `then`, `if`, `{`, `coproc` ...), or as the first shell or `eval` after a launcher (`WRAPPERS`: `sudo`, `env`, `xargs`, `timeout`, `find`, `uv`, `uvx`, `setsid` ...);
- in the script of `env -S '...'`, read as more arguments of env (`env -S '-i GIT_DIR=x git'`), with the words after it added as env adds them (`env -S 'git' push` and `env -S 'git #' push` run `git push`). The string is split into words as GNU env splits it:
  - env's own single and double quotes and escapes (`\t` is a tab inside a word);
  - `\_` outside double quotes is a word break, `\c` ends the string, and a word starting with `#` starts a comment up to the end of its line;
  - a literal space, tab, new line, vertical tab, form feed or carriage return is a blank;
  - `${NAME}` is a value the hook cannot see;
  - a string env would refuse (an unknown escape, `$` without `{NAME}`, an unclosed quote) asks.

  The same applies to `flock <lock> -c '...'` (also `-iS`, `--split-string=`, `--command=`, and after another launcher);
- in what `watch` runs through `sh -c` (its words after its options, joined; with `-x` its words are read as a command, so `watch -x env -S '...'` is checked too) and in each word of `parallel` that is not an option and holds a blank or `;`, `&`, `|`, since any of them may be the command it runs through a shell. In a command that starts with a launcher, `env` and `flock` scripts are checked at any later position, and `watch` and `parallel` only among the launchers before the program. The same applies to each `find -exec` command;
- in bundled short options (`-nm`, `-am`) and in long options shortened to a prefix of one letter or more (`--am`, `git add --a`), since git takes a unique prefix as the whole option.

Three more rules decide what counts as a call:

- Heredoc bodies: any other heredoc body (the lines between `<<EOF` and `EOF`) is not read as commands, so a commit message may name these commands; with an unquoted `<<EOF` its `$(...)` and backticks are still checked, since the shell runs them, and a body given to a shell is checked as the shell gets it, after bash removes the `\` of `\$`, `` \` `` and `\\`.
- Words, not meaning: the hook reads words, not what git will do, so `echo git push` is denied too. A relative path such as `vendor/git` in an argument is a folder, not git; as the program (`tools/git push`), and anywhere as `/usr/bin/git`, `./git`, `../bin/git`, `~/bin/git` or `$HOME/bin/git`, it is git. A program named `git-<sub>` is `git <sub>` (`/usr/lib/git-core/git-push` is `git push`; `man git-push` passes). A program named by a substitution (`$(command -v git) push`) asks.
- Asking: an unknown call asks only when `git` or `gh` is the command's program. That includes the program after launchers, their options and values, and `VAR=x` words (`timeout -s KILL 5 git x`, `sudo -u root git x`, `env --unset FOO git x`, `env LC_ALL=C git x`, `uv run git x`), after the lock file of `flock` (`flock -w 5 /tmp/l git x`), and after each `-exec`, `-execdir`, `-ok` or `-okdir` of `find`, where `VAR=x` words are checked too. So `grep -rn git docs` and `uv run pytest -k git` run without a prompt.

## Asked

Besides unknown calls, the hook asks you when it cannot see enough:

- a command it cannot parse (unbalanced quotes, a heredoc with no end line), and any error the hook raises while checking;
- an unquoted brace expansion such as `g{i,}t` or `{a..c}`, one word that bash turns into several (`{}`, `${x,,}` and `x={a,b}` are not brace expansions);
- a `git`, `gh`, shell or `eval` program after `xargs` or `parallel`, unless it is denied, since its subcommand or script may come from the inputs (`echo push | xargs git`, `xargs -I{} sh -c '{}'`), and an `env -S` or `flock -c` script after them (`xargs -I{} env -S '{}'`);
- variables read from a file the hook cannot see: `env -f` or `--file`, `uv run --env-file`, and `UV_ENV_FILE` set or exported;
- `GIT_CONFIG_GLOBAL=/dev/null` or `GIT_CONFIG_NOSYSTEM` set for a program that is not git (`GIT_CONFIG_GLOBAL=/dev/null uv run pytest`), since it may run git;
- `git fetch` with a refspec that names a destination (`src:dst`), or with `--stdin`, which reads refspecs the hook cannot see;
- a `gh` call with an unknown option before its group or action, since the option may take the next word as its value (`gh pr -A view merge 1` may run `merge`); a denied action is still denied;
- a shell, `.` or `source` as the program, also after launchers (`timeout 5 bash`), that reads its script from stdin with no heredoc or here-string (`echo ... | bash`, `bash < file`, `echo ... | sudo bash /dev/stdin`, `source /dev/stdin`), and a startup file that is stdin with no heredoc on the same command (`export BASH_ENV=/dev/stdin`), or `export BASH_ENV` or `export ENV` without a value; `command -v bash` passes;
- a shell, `.` or `source` whose script file or `--rcfile` is a process substitution, also after a launcher (`bash <(...)`, `sudo bash <(...)`, `source <(...)`, `bash --rcfile <(...) -i`); in this and the case above, a denied call later in the command is still denied;
- `fc` in any form but `fc -l`, since it runs commands from the history;
- a program word with a glob that matches git, gh, a `git-<sub>` program, a shell, a launcher or another program the hook reads, as an executable file on disk (`/usr/bin/gi? push`), and a program word with a glob in a directory part (`/usr/*/git`), which the hook does not search; a `case` pattern such as `*.py)` passes when it matches no such file;
- a path for `git add`, `git commit` or `git rm` that a substitution may turn into a whole tree (`git add $(git diff --name-only)`; `"$(pwd)/src/a.py"` is fine), and `--pathspec-from-file` on those three.

## What it does not catch

It guards against mistakes, not a hostile command. Bash can run text in many ways (variables, `eval`, generated scripts), so the hook cannot parse every form. The hook handles a new form only if Claude could write it by mistake. A form that only a deliberate bypass would use is listed below and not handled. To make sure history cannot be published or rewritten on the server, protect the branch on GitHub or keep push credentials away from the session; the hook does not guarantee this.

It does not see:

- a command that runs while the hook cannot: if `python3` is missing or the hook takes more than 20 s, the command runs unchecked;
- scripts that call git (including `bash script.sh`), and commands `parallel` reads from stdin (`echo 'git push' | parallel`) or splits over several quoted words (`parallel "git -C x" frob ::: a`);
- commands built from variables: a program (`g=git; $g push`, `${x:-git} push`, `g$@it push`), an option or a path (`git -c $key=x commit`, `git add $dir`);
- a script file that reaches stdin through a symlink, through a `PATH` set by an earlier command (`export PATH=/dev; bash stdin <<< '...'`), or through a directory change the hook does not follow, which runs unchecked. Only a `cd DIR` that is itself a top-level command moves the directory; `cd` inside `( )`, `{ }`, `then` or `do`, `pushd`, `cd` with no argument, `env -C DIR` and `sudo -D DIR` do not (`(cd /dev && bash stdin <<< '...')`);
- an alias whose value is only the start of a call (`alias g=git` then `g push`, with `expand_aliases` set): the value is checked, the later use is not;
- what an alias from `~/.gitconfig` runs (the hook asks about it but cannot tell you what it does);
- an unknown git call after a launcher argument the hook does not recognise (`taskset ff git x`): a denied call there is still denied, but an unknown one runs without a prompt. Recognised arguments are options, numbers with an optional `s`, `m`, `h` or `d`, `infinity`, hex numbers starting `0x`, `run`, `exec` and `VAR=x` (`LAUNCHER_ARG` in the hook);
- a shell, `env -S` or `flock -c` script run by a program that is not a launcher (`strace env -S '...'`);
- a git variable assigned inside `[[ ... ]]` or an array index (`[[ GIT_DIR=1 -eq 1 ]]`, `a[GIT_DIR=1]=x`), both of which bash evaluates as arithmetic;
- a `GIT_AUTHOR_*` or `GIT_COMMITTER_*` variable already set in the environment Claude starts in, for example from a shell profile.

Those are left to the rules in the starter `CLAUDE.md` (see [Starter](../../README.md#starter)). The deny rules in the starter `settings.json` stay as a second layer; a rule such as `Bash(git commit --amend*)` matches only a command that starts with that text, so `git commit -m x --amend` passes it.

## Read-only agents

The agents in the `auditors`, `docs` (except `doc-writer`), `research` and `verify` plugins have no Edit or Write tool. All keep Bash to run checks except `codebase-guide` and `researcher`, which have none. A second hook, `hooks/readonly_agents.py`, runs before each Bash command. It reads the `agent_type` field of the hook input and, when the call comes from one of those agents, denies:

- a redirect to a file (`>`, `>>`, `>|`), except to `/dev/null`, `/dev/stderr`, `/dev/stdout`, `/dev/tty` and `2>&1` and similar;
- `tee`, `rm`, `rmdir`, `mv`, `cp`, `touch`, `mkdir`, `truncate`, `chmod`, `chown`, `ln`, `install`, `shred`, `unlink`, `rsync`, `patch`, `dd of=`, `sed -i`, `perl -i`, `find -delete` and `find -fprint`;
- `git add`, `commit`, `rm`, `mv`, `restore`, `apply` and `stash`, except `git stash list`, `git stash show` and `git apply --check`;
- the same inside `find -exec` and inside a `bash -c` (or `sh`, `zsh`, `dash`) script, to 3 levels;
- a `python -c` script with `write_text`, `write_bytes`, `unlink`, `rmtree`, `shutil`, `subprocess`, `os.remove`, `os.rename`, `os.replace`, `os.system`, `mkdir`, `touch` or `open` in a write mode.

`perf-auditor` may also write under `target/`, `.pytest_cache/` and `build/`. A command the hook fails to parse or check asks. A denied agent sees "Report the finding instead, or ask the main session to run it." The main session and `doc-writer` are not checked. Like the git hook it guards against mistakes: a script file or a variable can still hide a write, and a harmless command can be denied (a heredoc body that holds `rm x` reads as a command).

## Tool routing

A third hook, `hooks/tool_routing.py`, runs before each Bash and Monitor command of every session and acts on three habits that a rule in `CLAUDE.md` did not stop, each with the tool to use instead: it asks before a risky in-place edit by script, and denies `gradlew` beside `make gradle` and adb steps of the `android-ui` skill (one adb form asks). It reads commands with the same parser as the git hook, so it also finds them after `&&`, `;`, launchers such as `env`, `timeout` and `xargs`, inside `bash -c` scripts (to 3 levels), heredocs and `find -exec`. It cannot be turned off apart from the plugin; to drop it, delete its entry from `hooks/hooks.json` in your fork. The adb denies point at the skill of the `android-ui` plugin, so install that plugin too.

Edits in place pass when git can undo them, and ask otherwise; the question names the reason and suggests the Edit or Write tool, so the change shows as a diff. An edit asks when any of these holds:

- the files are not known before it runs: none named (`xargs sed -i`), a variable (`"$f"`), a substitution (`$(git ls-files)`), a glob (`*.md`, also in a Python string) or `find -exec ... {}`;
- the edits of one Bash command touch more than 5 files outside `/tmp/` in all, counted across its `;` and `&&` parts (a bulk edit);
- `git status` lists a file outside `/tmp/`: it is untracked, ignored or has uncommitted changes (staged or not), so git cannot bring back its present content; or git fails on it, as for a file outside any repository (`~/.bashrc`).

Files under `/tmp/` always pass. The hook runs `git status` once per command, with `core.fsmonitor` off so a repository's own config starts no program. For Python, every file name in code that writes counts as edited, also one it only reads.

The hook recognises these edits:

- `sed` with `-i`, `-i.bak`, `-Ei`, `--in-place[=SUFFIX]`, also after the script or a file (GNU sed reads options anywhere); `perl` with `i` among its switches (`-pi`, `-i -pe`, `-0777 -pi`); `awk` or `gawk` with `-i inplace`, `-i inplace.awk` or `--include inplace`;
- Python, also through `uv run`, when all of these hold:
  - it runs code from `-c`, from stdin, or from a script under `/tmp/`; the hook also reads every heredoc of the same command, which catches `cat > /tmp/f.py <<EOF ... python3 /tmp/f.py` and `cat <<EOF | python3`;
  - the code writes: `write_text`, `write_bytes`, `open` or `Path.open` in a write, append, exclusive or update mode, `os.replace`, `os.rename`, `shutil.copy*`, `shutil.move` or `inplace=True`;
  - the code holds a string literal naming a file that ends in `.py`, `.kt`, `.kts`, `.java`, `.rs`, `.ml`, `.mli`, `.md`, `.json`, `.toml`, `.yaml`, `.yml`, `.xml`, `.gradle`, `.sh` or `.txt` (a path built from parts is not seen).

`python -m` and scripts outside `/tmp/` (the project's own tools) pass.

`gradlew` run directly (`./gradlew`, `app/gradlew`, `bash gradlew`, after `cd app &&`), denied when the `Makefile` next to it has a `gradle:` target: run `make gradle ARGS="<tasks>"` there, which sets `JAVA_HOME` and `ANDROID_HOME`.

adb calls that do a step of the `android-ui` skill, denied with the step to use: `adb shell input text`, `keyevent`, `press` and `swipe`, with or without an input source (`input keyboard text`); `adb shell uiautomator dump`; `screencap` through `shell` or `exec-out`; `adb shell am start`, `start-activity` and `force-stop`; `adb logcat -b crash` without `-c`. `adb shell input tap X Y` asks, since the skill allows a tap by coordinates for a node with no label. Other adb calls pass, such as `adb devices`, `getprop`, `emu`, `install`, `settings`, `dumpsys` and `logcat -c`.

A command the hook fails to parse asks. A command name held in a variable (`$ADB shell input`) is not seen.

## Tests

Only in a clone of the repository, not in a marketplace install: from the repository root, `python3 -I -B -m pytest -p no:cacheprovider tests/` (needs pytest) checks that sample commands are denied, passed or put to you as a question, for all three hooks.
