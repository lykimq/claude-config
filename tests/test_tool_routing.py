"""Run the git-safety plugin's tool-routing hook as Claude Code does."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = (
    Path(__file__).resolve().parent.parent
    / "plugins"
    / "git-safety"
    / "hooks"
    / "tool_routing.py"
)


def run_hook(command: str, cwd: str = "/home/u/repo") -> str:
    payload = {"tool_input": {"command": command}, "cwd": cwd}
    return subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def verdict(out: str) -> str:
    return (
        json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"
    )


EDIT_DENIED = [
    "sed -i 's/a/b/' src/a.py",
    "sed -i.bak 's/a/b/' src/a.py",
    "sed -Ei 's/a/b/' README.md",
    "sed -n -i 's/a/b/p' src/a.py",
    "sed --in-place -e 's/a/b/' -e 's/c/d/' a.kt",
    "sed --in-place=.orig 's/a/b/' a.kt",
    "sed -i -e 's/a/b/' /tmp/x.txt src/a.py",
    "sed -i 's/a/b/' $(git ls-files)",
    "perl -pi -e 's/a/b/' src/a.py",
    "perl -i -pe 's/a/b/' src/a.py",
    "perl -0777 -pi -e 's/a/b/' src/a.py",
    "perl -pi.bak -e 's/a/b/' src/a.py",
    "perl -00 -pi -e 's/a/b/' src/a.py",
    "sed 's/a/b/' -i src/a.py",
    "sed 's/a/b/' src/a.py -i",
    "gawk -i inplace.awk '{print}' src/a.py",
    "cat > /tmp/x/fix.py <<'EOF'\nopen('src/a.py', 'w').write('x')\nEOF\npython3 /tmp/x/fix.py",
    "cat <<'EOF' | python3\nopen('src/a.py', 'w').write('x')\nEOF",
    'bash -c "echo \'x"; sed -i s/a/b/ x.py',
    "gawk -i inplace '{print}' src/a.py",
    "awk -i inplace -v x=1 '{print}' src/a.py",
    "python3 -c \"open('src/a.py', 'w').write('x')\"",
    "python3 -Ic \"from pathlib import Path; Path('a.kt').write_text('x')\"",
    "uv run python -c \"import pathlib; pathlib.Path('docs/x.md').write_text('y')\"",
    "python3 - <<'EOF'\np = 'app/src/Main.kt'\ns = open(p).read()\nopen(p, 'w').write(s)\nEOF",
    "python3 <<'EOF'\nimport os\nos.replace('new.json', 'data/x.json')\nEOF",
    "ls && python3 - <<'EOF'\nopen('a.py', mode='a').write('x')\nEOF",
    'bash -c "sed -i s/a/b/ x.py"',
    "find . -name '*.kt' -exec sed -i 's/a/b/' {} +",
    "git ls-files | xargs sed -i 's/a/b/'",
]

EDIT_PASSED = [
    "sed -n '1,20p' src/a.py",
    "sed 's/a/b/' src/a.py",
    "sed -e 's/i/j/' src/a.py",
    "sed -i 's/a/b/' /tmp/claude-1000/s/x/notes.txt",
    "cd /tmp/claude-1000 && sed -i 's/a/b/' x.py",
    "sed -i --expression 's/a/b/' /tmp/x.txt",
    "perl -00 -ne 'print' /tmp/x.txt",
    "cd /tmp/w && python3 -c \"open('a.py', 'w').write('x')\"",
    "perl -ne 'print if /x/' src/a.py",
    "perl -Fi -ane 'print' src/a.py",
    "perl -pe 's/a/b/' src/a.py",
    "awk '{print $1}' src/a.py",
    "python3 -I -c \"import sqlite3; print(sqlite3.connect('build/web.db').execute('select 1').fetchall())\"",
    "python3 -c \"print(open('src/a.py').read())\"",
    "python3 -c \"open('/tmp/x/a.py', 'w').write('x')\"",
    "python3 -c \"open('out.png', 'wb').write(b'')\"",
    "uv run python -m bibledb.build web",
    "python3 -m json.tool data/x.json",
    "python3 - <<'EOF'\nimport json\nprint(json.load(open('data/x.json')))\nEOF",
    "grep -n 'sed -i' README.md",
]


@pytest.mark.parametrize("command", EDIT_DENIED)
def test_in_place_edits_are_denied(command: str) -> None:
    out = run_hook(command)
    assert verdict(out) == "deny", out
    assert "Edit or Write" in out


@pytest.mark.parametrize("command", EDIT_PASSED)
def test_reads_and_tmp_edits_pass(command: str) -> None:
    assert verdict(run_hook(command)) == "pass"


def test_python_script_under_tmp_is_read(tmp_path: Path) -> None:
    # tmp_path is under /tmp on Linux, where the hook reads scripts.
    script = tmp_path / "edit.py"
    _ = script.write_text("open('src/a.py', 'w').write('x')\n")
    assert verdict(run_hook(f"python3 {script}")) == "deny"
    _ = script.write_text("print(open('src/a.py').read())\n")
    assert verdict(run_hook(f"python3 {script}")) == "pass"


def test_project_script_is_not_read() -> None:
    assert verdict(run_hook("python3 scripts/build_zips.py")) == "pass"


@pytest.fixture
def android(tmp_path: Path) -> Path:
    app = tmp_path / "app"
    app.mkdir()
    _ = (app / "Makefile").write_text(
        "verify:\n\t./gradlew test\n\ngradle:\n\t./gradlew $(ARGS)\n"
    )
    _ = (app / "gradlew").write_text("")
    return tmp_path


@pytest.mark.parametrize(
    "command",
    [
        "cd app && ./gradlew -q testDebugUnitTest",
        "app/gradlew connectedDebugAndroidTest",
        "cd app; timeout 600 ./gradlew installDebug",
        "cd app && env JAVA_HOME=/jdk ./gradlew assembleDebug",
        "cd app && bash gradlew tasks",
        "cd app && sh -x gradlew tasks",
        "bash -c 'cd app && ./gradlew lintDebug'",
    ],
)
def test_gradlew_beside_make_gradle_is_denied(android: Path, command: str) -> None:
    out = run_hook(command, str(android))
    assert verdict(out) == "deny", out
    assert "make gradle" in out


@pytest.mark.parametrize(
    "command",
    [
        'cd app && make gradle ARGS="-q testDebugUnitTest"',
        "make -C app verify",
        "grep gradlew app/Makefile",
        "./gradlew tasks",  # no Makefile next to it
    ],
)
def test_make_and_other_gradlew_pass(android: Path, command: str) -> None:
    assert verdict(run_hook(command, str(android))) == "pass"


def test_gradlew_beside_makefile_without_gradle_target_passes(tmp_path: Path) -> None:
    _ = (tmp_path / "Makefile").write_text("verify:\n\t./gradlew test\n")
    assert verdict(run_hook("./gradlew test", str(tmp_path))) == "pass"


ADB_DENIED = [
    "adb shell input text hello",
    "adb shell input keyevent 4",
    "adb shell input keyboard text hi",
    "adb -s emulator-5554 shell input swipe 500 1500 500 500",
    "adb -e shell 'input keyevent ENTER'",
    "adb shell uiautomator dump /sdcard/ui.xml",
    "adb exec-out screencap -p > /tmp/s.png",
    "adb shell screencap -p /sdcard/s.png",
    "adb shell am start -n org.x/.MainActivity",
    "adb shell am force-stop org.x",
    "adb logcat -d -b crash",
    "adb logcat --buffer=crash -d",
    "ANDROID_SERIAL=emulator-5554 adb shell input text x",
]

ADB_PASSED = [
    "adb devices",
    "adb shell getprop sys.boot_completed",
    "adb emu avd name",
    "adb install -r app.apk",
    "adb shell settings put system font_scale 1.3",
    "adb shell dumpsys window",
    "adb logcat -b crash -c",
    "adb logcat -d | tail",
    "adb wait-for-device",
    "python3 -I ui.py start:org.x tap:Search shot:/tmp/s.png",
]


@pytest.mark.parametrize("command", ADB_DENIED)
def test_adb_steps_of_android_ui_are_denied(command: str) -> None:
    out = run_hook(command)
    assert verdict(out) == "deny", out
    assert "android-ui" in out


@pytest.mark.parametrize("command", ADB_PASSED)
def test_other_adb_calls_pass(command: str) -> None:
    assert verdict(run_hook(command)) == "pass"


@pytest.mark.parametrize(
    "command", ["adb shell input tap 540 1200", "adb shell 'input tap 1 2'"]
)
def test_adb_tap_by_coordinates_asks(command: str) -> None:
    assert verdict(run_hook(command)) == "ask"


def test_deny_wins_over_ask() -> None:
    assert verdict(run_hook("adb shell input tap 1 2; sed -i s/a/b/ x.py")) == "deny"


def test_unparsable_command_asks() -> None:
    assert verdict(run_hook("sed -i 's/a/b x.py")) == "ask"
