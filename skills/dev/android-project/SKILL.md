---
name: android-project
description:
  Use when a task makes a Kotlin and Jetpack Compose Android app faster or lighter on the device, such as
  frame rate, jank, recomposition, animation cost, CPU or battery use, or the regression tests and debug
  diagnostics that guard them. Not for build speed or phone verification (use
  [android-dev-slim](../../testing/android-dev-slim/SKILL.md)), general Android coding style or store
  publishing.
---

# android-project

Keep an Android app fast and frugal on the device: smooth frames, little work when nothing on screen changes,
and a budget that tests and a recording tool can check.

Builds and phone checks (adb installs, Gradle runs, emulators) follow
[android-dev-slim](../../testing/android-dev-slim/SKILL.md). Use that skill alongside this one whenever you
build or put the app on the phone.

## Order of work

1. **Write the budget first.** Name the numbers the app must meet: foreground cores, frames a second when idle
   and when animating, janky share, p50, p90 and p99 frame time, and background CPU. Give each number its
   source or say it is a judgment. A missing sample is reported as missing, never as a pass. Details in
   `references/measure.md`.
2. **Measure before you fix.** Take a trace or a 60 s sample on the phone, on the screen the user sees, with
   the interaction the user does. A fix chosen without a measurement can leave the frame rate where it was.
   Record the expected numbers in the change, then re-measure.
3. **Fix the cause the measurement names.** Usually one of the rules in `references/compose.md`: state written
   too often, work done while nothing shows, objects built per frame, or a whole screen recomposing for one
   number.
4. **Guard it.** Add a JVM regression test that fails when the cost returns (`references/tests.md`), so the
   budget holds without a phone.

## What to read

- `references/measure.md`: the budget numbers, the adb commands for frames and CPU, reading a trace, and the
  in-app sampling flag.
- `references/compose.md`: recomposition, deferred reads, animation clocks, hidden screens, and draw-phase
  allocation.
- `references/tests.md`: JVM tests with Robolectric and Compose UI test, fake frame clocks, the JDK pin, and
  debug-only diagnostics dependencies.
- `references/battery.md`: what drains battery in an animated app, and the batterystats check.

## Rules that cut across the references

- Judge CPU per frame, not only in cores. More frames can raise total cores while each frame costs less.
- Count every source of frames. A glow, a burst or a tap ring asks for frames as much as the main clock does.
- A tighter frame cap is a product decision. Change a budget number only in its file and its spec, with the
  reason.
- Do not call a change done on a test alone. A JVM test proves the rule; only the phone shows the frame rate.
