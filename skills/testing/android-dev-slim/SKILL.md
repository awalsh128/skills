---
name: android-dev-slim
description:
  Use when a task builds, installs, runs, reviews or QAs an Android app, or the user says "push it to my
  phone". Keeps Android development light on this machine, with few and narrow builds and tests, and
  verification on the user's physical phone over adb, with no emulator or Playwright unless asked. Not for
  general Android coding style, Gradle build performance investigation or store publishing.
---

# android-dev-slim

Spend as little of this machine as the task allows: build less, test less, run one thing at a time.

Verify on the connected phone over adb. Use an emulator (QEMU) or Playwright only when the user explicitly
asks for one.

The phone is the user's own. Ask before you uninstall, clear app data (`pm clear`) or clear logs
(`logcat -c`). Drive only the app under test, and restore every phone or app setting you change (read the old
value first).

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
- **One heavy run at a time:** check `pgrep -af 'gradlew|playwright|vitest|tsc'` and wait for any other build
  or test run. This covers tests too.
- **Modest:** run under `nice -n 10`, with `--priority=low` (`nice` does not reach a daemon that is already
  running) and `--max-workers=2`. Reuse the daemon. Keep `JAVA_HOME` the same between runs and pass no new JVM
  or heap arguments, since either can start another daemon. Do not edit the repo's or the user's Gradle config
  (`gradle.properties`, wrapper, build files) to save resources unless asked.

```bash
JAVA_HOME="$JDK" ANDROID_HOME="$SDK" nice -n 10 ./gradlew --priority=low --max-workers=2 :app:assembleDebug
```

## 3. Test

Run only the tests the change affects, with the same environment and flags as the build. Run local (JVM) unit
tests before anything on the phone.

```bash
./gradlew :app:testDebugUnitTest --tests 'com.example.FooTest'   # module, variant and class
```

Run instrumented tests (`connected<Variant>AndroidTest`) only for behavior that needs a device, and ask first,
because Gradle may uninstall the app afterwards and erase its data. Run the full suite only when the user asks
or the repo's instructions require it.

## 4. Install and launch

```bash
"$SDK"/build-tools/<version>/aapt2 dump packagename "$APK"   # gives $PKG
adb -s "$S" shell "date '+%F %T'"                            # note it before installing
adb -s "$S" install -r "$APK"
adb -s "$S" shell dumpsys package "$PKG" | grep lastUpdateTime
adb -s "$S" shell cmd package resolve-activity --brief -c android.intent.category.LAUNCHER "$PKG"
adb -s "$S" shell am start -W -n "$COMPONENT"                # last line of the command above
adb -s "$S" shell pidof "$PKG"
adb -s "$S" shell dumpsys activity activities | grep topResumedActivity
adb -s "$S" logcat -b crash -d -t 100
```

Done when `lastUpdateTime` is later than the noted time, `am start` prints `Status: ok`, the app has a pid and
is the top activity, and the crash log has no new entry for it. If the install fails (signature mismatch,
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

## 6. Report

List what you checked on the phone and what you did not. You cannot hear audio or judge touch feel, so ask the
user to check those. TalkBack and the largest text size count as unchecked unless you tested them.
