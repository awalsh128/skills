---
name: android-dev-slim
description:
  Use before any Android build, test, install or run step (./gradlew assemble or test, connected tests, adb
  install, adb shell, starting or killing an emulator, launching an APK), for Android QA, for a long
  simulation or tuner in an Android project, when Gradle builds or test runs are slow, or when the user says
  "push it to my phone". Keeps builds and tests few and narrow and verifies on the user's phone over adb. Not
  for general Android coding style, nor for the app's speed on the device or Google Play publishing (use
  [android-project](../../dev/android-project/SKILL.md)).
---

# android-dev-slim

Spend as little of this machine as the task allows: build less, test less, run one thing at a time.

Verify on the connected phone over adb. Use an emulator (QEMU) or Playwright only when the user explicitly
asks for one.

The phone is the user's own. Check it read-only: leave system settings (auto-rotate, font scale) as they are
unless asked. Ask before you uninstall, clear app data (`pm clear`) or clear logs (`logcat -c`). Drive only
the app under test, and restore every app setting you change, such as `cmd locale set-app-locales` (read the
old value first).

Everything you start ends by the end of your turn: builds, emulators, servers, browser tabs, watchers and wait
loops. Before you report, check for any you started and stop them.

**Limits:** when this machine or the repo sets its own limits for heavy runs (a wrapper command, a config
file, a rule in `AGENTS.md` or `CLAUDE.md`), use those in place of the worker, core, priority, memory and lock
values below. The values here are the default where nothing else is set.

## 1. Find the phone

```bash
adb devices -l                                            # state must be `device`
adb -s "$S" shell dumpsys trust | grep '(current)'        # unlocked has deviceLocked=0
adb -s "$S" shell dumpsys window policy | grep -A3 KeyguardServiceDelegate   # unlocked has showing=false
adb -s "$S" shell dumpsys power | grep 'mWakefulness='    # ready is Awake
```

`$S` is the phone's serial; ignore `emulator-*` entries. Stop and ask the user when there is no phone, it is
`unauthorized` or `offline`, it is locked or asleep, or several phones are listed. In a Pane Session, a worker
reports blocked instead. Waiting for the user is the only fallback.

## 2. Build

- **SDK:** take `sdk.dir` from `local.properties`, else `$ANDROID_HOME`, else `~/Android/Sdk` or
  `~/android-sdk`. Check that the directory exists and has `platforms/` before using it.
- **JDK:** read the version the project's Gradle and Android plugin need, then pick a match
  (`ls /usr/lib/jvm`, Android Studio's `jbr`) and check `"$JDK/bin/javac" -version`.
- **Skip:** do not build when nothing that affects the APK changed since the APK you have, such as only docs,
  CI files or test sources. If you cannot tell, build.
- **Narrow:** build only the module and variant needed (`:app:assembleDebug`, `:app:assembleDemoDebug`), never
  `build`, a bare `assemble` or `clean` unless the task needs it.
- **One heavy run at a time:** across the whole machine, every agent and worktree, not only yours. This covers
  tests too. Check with a bracketed pattern, so the check does not match its own shell or another agent's wait
  loop, and give the wait a deadline. Write the bare tool names nowhere else in the waiting command. The
  `grep` skips `claude` processes, whose prompts can name the tools, and any match whose command line is a
  `while pgrep` loop, which is a waiter, not a build.

  ```bash
  timeout 1800 sh -c 'while pgrep -f "[g]radlew|[p]laywright|[v]itest|[t]sc " |
    xargs -r ps -o comm=,pid=,args= -p | grep -vE "^(claude|[0-9.]+) |while pgrep" >/dev/null
  do sleep 30; done'
  ```

  Two agents can both see a free machine and start together, so after the wait, take the machine-wide lock and
  run the build inside it. Never leave a build queued to start by itself later (a background "run when free"
  loop): when you are told to hold, stop the queued command too.

  ```bash
  flock --timeout 1800 /tmp/heavy-run.lock <build or test command>
  ```

- **One change per build:** build, verify and install each change as soon as it is ready, rather than batching
  several into one long build.
- **Modest:** run under `nice -n 10`, with `--priority=low` (`nice` does not reach a daemon that is already
  running) and `--max-workers=2`. Reuse the daemon, except for a memory-capped run (section 3). Keep
  `JAVA_HOME` the same between runs and pass no new JVM or heap arguments, since either can start another
  daemon. Do not edit the repo's or the user's Gradle config (`gradle.properties`, wrapper, build files) to
  save resources unless asked.

```bash
JAVA_HOME="$JDK" ANDROID_HOME="$SDK" nice -n 10 ./gradlew --priority=low --max-workers=2 :app:assembleDebug
```

- **Disk:** keep the newest few APK copies you made and delete the rest. Keep Gradle's shared cache; clearing
  it makes the next build download and rebuild everything.
- **Committed work:** before you report that a commit builds or works, check `git status` for untracked files
  (`git commit -a` skips them) and build the commit from a clean checkout, such as a fresh worktree.

## 3. Test

Run only the tests the change affects, with the same environment and flags as the build. Run local (JVM) unit
tests before anything on the phone.

```bash
./gradlew :app:testDebugUnitTest --tests 'com.example.FooTest'   # module, variant and class
```

Run a search, simulation or tuner (balance tuning, fuzzing) once per task, on one core, at the lowest
priority, under a hard time limit. When it is stopped or times out, report the result and wait for the user
before you run it again.

```bash
timeout 600 taskset -c 0 nice -n 19 <command>   # also set the tool's own thread count to 1
```

A test or script that loops over images, frames or large files (screenshot and render tests, video frames,
asset generation) can fill the machine's memory and freeze it. Its bitmaps and canvases live in native memory,
which the JVM's heap limit (`-Xmx`, `maxHeapSize`) does not cover. For any such run:

- **Cap the whole process tree:** run it under a hard memory limit, so a leak fails the run instead of
  freezing the machine. With Gradle, pass `--no-daemon` so the test JVMs start inside the cap; a daemon that
  is already running sits outside it.

  ```bash
  systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=0 nice -n 10 ./gradlew --no-daemon <task>
  ```

  A script that runs several Gradle builds under one cap can let them share a daemon instead of starting a new
  one each time. Inside the script, export
  `GRADLE_OPTS="-Dorg.gradle.daemon=true -Dorg.gradle.daemon.registry.base=<a folder in this worktree>"`, so
  the daemon starts inside the cap and no other project uses it, and run `./gradlew --stop` from an exit trap
  with the same setting.

- **Free each item when done:** recycle each bitmap, detach each canvas from its bitmap
  (`canvas.setBitmap(null)`) and close each stream inside the loop. Never keep a list of frames.
- **Try a small sample first:** run a few dozen items and log the process's memory (`ps -o rss= -p <pid>`)
  every N items. It must stay flat; if it grows with each item, fix the leak before the full run.
- **Watch the full run:** if memory keeps climbing or output stops moving, stop it and report.

Run instrumented tests (`connected<Variant>AndroidTest`) only for behavior that needs a device, and ask first,
because Gradle may uninstall the app afterwards and erase its data. Run the full suite only when the user asks
or the repo's instructions require it.

## 4. Install and launch

The user may be using the phone. Look at `topResumedActivity` first: when another app is in front, install
without launching, and ask or wait before you bring the app up. When the app itself is in front, installing
closes it, so ask or wait for that too.

```bash
adb -s "$S" shell dumpsys activity activities | grep topResumedActivity   # what the user has in front
"$SDK"/build-tools/<version>/aapt2 dump packagename "$APK"   # gives $PKG
adb -s "$S" shell "date +'%m-%d %H:%M:%S.000'"              # $T, noted before installing
adb -s "$S" install -r "$APK"
adb -s "$S" shell dumpsys package "$PKG" | grep lastUpdateTime
adb -s "$S" shell cmd package resolve-activity --brief -c android.intent.category.LAUNCHER "$PKG"
adb -s "$S" shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER \
  -n "$COMPONENT"                                            # last line of the command above
adb -s "$S" shell pidof "$PKG"
adb -s "$S" shell dumpsys activity activities | grep topResumedActivity
adb -s "$S" logcat -b crash -d -T "$T"                       # crashes since $T, log left intact
```

Launch with the action and category, as the app's icon does. With `-n` alone, a later tap on the icon can open
a second copy of the activity on top of the first, and going back to the old copy can save stale data.

Done when `lastUpdateTime` is later than `$T`, `am start` prints `Status: ok`, the app has a pid and is the
top activity, and the crash log since `$T` has no entry for it. If the install fails (signature mismatch,
version downgrade), report the error and ask; the usual fix, uninstalling, erases the app's data.

## 5. Drive the app

Before the first tap, tell the user what you will tap through, since it can add data such as log entries.
Before each input, check that `topResumedActivity` is still the app under test.

```bash
adb -s "$S" exec-out uiautomator dump /dev/tty     # text and bounds of what is on screen
adb -s "$S" exec-out screencap -p > screen.png     # save in a scratch directory
adb -s "$S" shell input tap <x> <y>
adb -s "$S" shell input swipe <x1> <y1> <x2> <y2> 500
adb -s "$S" shell input text 'two%swords'          # %s is a space
adb -s "$S" shell input keyevent KEYCODE_BACK
```

## 6. Emulator, only when asked

Run one, headless and on fewer cores, and stop it as soon as the check is done. If it dies early, look for a
CPU or time limit set on this machine before you debug the harness. Other agents may run emulators too, so
note your own emulator's serial from `adb devices` right after it boots and kill only that one. Before you end
your turn, check that no emulator you started is still running.

```bash
emulator -avd "$AVD" -no-window -no-audio -no-boot-anim -cores 2 &
adb devices                       # note the new emulator-NNNN serial as yours
adb -s emulator-NNNN emu kill     # your serial, not another agent's
```

## 7. Slow builds and test runs

Only when the user asks for faster builds; this is the case where editing the repo's Gradle config is part of
the task.

1. **Measure.** Time every step of the slow command, the ones outside Gradle too, and use `--profile` for the
   Gradle part, which writes a local report. Ask before `--scan`: it uploads build details to a public server.
   Take the baseline with empty build folders and `--no-build-cache`, and time each trial the same way with no
   other heavy run beside it.
2. **Change one thing at a time**, largest cost first, and keep it only when it saves time. Candidates:
   - independent checks (lint, scripts, other suites) run side by side
   - `org.gradle.parallel=true` when there are several modules, and `org.gradle.caching=true`
   - `maxParallelForks` on unit tests, after checking that they share no files or ports
   - the longest test class split, since one class runs in one JVM
   - one daemon for several builds in a row (section 3)
   - `org.gradle.configuration-cache=true`, which helps short repeated builds more than a long full check
3. **Prove nothing was lost.** The number of tests in each suite is the same before and after, apart from
   splits you can account for, and the full run passes three times in a row. Stay within the machine's memory
   and CPU limits.
4. **Report** the time before and after each change, including the ones you dropped.

## 8. Report

List what you checked on the phone and what you did not. You cannot hear audio or judge touch feel, so ask the
user to check those. Test audio muted or headless, so nothing plays aloud on this machine. TalkBack and the
largest text size count as unchecked unless you tested them.
