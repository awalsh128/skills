---
name: android-phone-testing
description:
  Use when a task builds, installs, runs, reviews or QAs an Android app, or the user says "push it to my
  phone". Verifies the app on the user's physical phone over adb, with no emulator or Playwright unless asked.
  Not for general Android coding style, Gradle build performance or store publishing.
---

# android-phone-testing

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
- **One heavy build at a time:** if `pgrep -af gradlew` shows a build, wait for it.

```bash
JAVA_HOME="$JDK" ANDROID_HOME="$SDK" nice -n 10 ./gradlew assembleDebug
```

## 3. Install and launch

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

## 4. Drive the app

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

## 5. Report

List what you checked on the phone and what you did not. You cannot hear audio or judge touch feel, so ask the
user to check those. TalkBack and the largest text size count as unchecked unless you tested them.
