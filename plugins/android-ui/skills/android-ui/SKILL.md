---
name: android-ui
description: Drives an Android app on an emulator or device through adb - tap a node by its text or content-desc, type, swipe, press keys, list what is on screen, take screenshots, read the crash log - with one script instead of a helper written again each session. Use to check a visible change on an emulator, take screenshots for review, or reproduce a UI bug. Not for building or installing the APK (use the project's make or gradle targets) or for instrumented tests.
---

# Android UI

Run steps in order with one command; each step waits for the screen to settle:

```bash
S=$(mktemp -d)  # screenshot folder outside the repository
python3 -I "${CLAUDE_SKILL_DIR}/ui.py" start:org.example tap:Search type:"John 3:16" key:ENTER shot:"$S/search.png"
```

Run `ui.py` with no argument for the list of steps. The ones used most:

| Step | Does |
| :--- | :--- |
| `tap:LABEL` | taps the node whose text or content-desc equals LABEL, waiting up to 15 s for it |
| `tap~:TEXT` | the same, for a node whose text or content-desc contains TEXT |
| `long:LABEL` | long-press |
| `texts` | prints each visible text and content-desc with its centre (y, x) |
| `type:TEXT`, `key:KEY`, `back` | text into the focused field; a key event such as `ENTER` or `4` |
| `swipe:up` | scrolls the content up; also `down`, `left`, `right` |
| `shot:PATH` | saves a PNG; open the image to see the screen (the Read tool in Claude Code) |
| `start:PKG`, `stop:PKG`, `crash` | launch, force-stop, print the crash log |

## Rules

1. Find the device first: `adb devices`. With more than one attached, `export ANDROID_SERIAL=<serial>` in the same command; the script never picks one itself. adb comes from `$ANDROID_HOME/platform-tools`, then `~/Android/Sdk/platform-tools`, then `PATH`.
2. Tap by label, never by pixel coordinates copied from an earlier screenshot: coordinates change with screen size, font scale and scroll position. When a node has no text or content-desc, add a content-desc in the app (it helps accessibility too) before falling back to `adb shell input tap X Y`.
3. When a step fails, the script exits non-zero and prints what is on screen; read that list before retrying with another label. Several matches tap the first and say how many there were.
4. Save screenshots to a temporary folder outside the repository (the session scratchpad in Claude Code), or to the folder the project names for them, and look at each one before reporting what it shows.
5. After a crash, run `crash` and quote the exception in the report.
6. Settings that change the device (`cmd uimode night yes`, `settings put system font_scale 1.3`, wifi off) are reset at the end of the run, and the report says they were changed.
