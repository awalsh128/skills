---
name: android-project
description:
  Use when a task makes a Kotlin and Jetpack Compose Android app faster or lighter on the device (frame rate,
  jank, recomposition, animation cost, CPU, battery, and the tests and diagnostics that guard them), or takes
  an Android app onto Google Play (developer account choices, upload key, release bundle checks, store
  listing, App content and Data safety answers, testing tracks, production). Not for build speed or phone
  verification (use [android-dev-slim](../../testing/android-dev-slim/SKILL.md)), CI workflow files (use
  [github-cicd](../../github/github-cicd/SKILL.md)) or general Android coding style.
---

# android-project

Two separate tasks. Read only the section that matches, and only the references it names.

- **The app is slow, janky or drains the battery:** go to [Performance](#performance).
- **The app is going onto Google Play, or a Play release needs something:** go to [Google Play](#google-play).

Builds and phone checks (adb installs, Gradle runs, emulators) follow
[android-dev-slim](../../testing/android-dev-slim/SKILL.md). Use that skill alongside this one whenever you
build or put the app on the phone.

## Performance

Keep an Android app fast and frugal on the device: smooth frames, little work when nothing on screen changes,
and a budget that tests and a recording tool can check.

### Order of work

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

### What to read

- `references/measure.md`: the budget numbers, the adb commands for frames and CPU, reading a trace, and the
  in-app sampling flag.
- `references/compose.md`: recomposition, deferred reads, animation clocks, hidden screens, and draw-phase
  allocation.
- `references/tests.md`: JVM tests with Robolectric and Compose UI test, fake frame clocks, the JDK pin, and
  debug-only diagnostics dependencies.
- `references/battery.md`: what drains battery in an animated app, and the batterystats check.

### Rules that cut across the references

- Judge CPU per frame, not only in cores. More frames can raise total cores while each frame costs less.
- Count every source of frames. A glow, a burst or a tap ring asks for frames as much as the main clock does.
- A tighter frame cap is a product decision. Change a budget number only in its file and its spec, with the
  reason.
- Do not call a change done on a test alone. A JVM test proves the rule; only the phone shows the frame rate.

## Google Play

Take the person from "the app builds" to "testers can install it", then to production. Make every artifact you
can, and hand over one ordered list of what only the person can do, with the exact value for each step.

Limits that hold at every step, also when you have browser tools:

- The person opens and pays for the account, proves identity, accepts agreements, makes and keeps the key and
  password, submits legal declarations, presses upload, and rolls out or publishes. You draft and check.
- Never ask for, read or print a key or password. If one appears in the chat, say so and have the person
  replace it.
- Ask before anything that publishes or reaches other people, such as hosting the privacy policy or sending an
  invitation.
- Take every Play limit and rule from the references or the Google page they cite, not from memory. Play's
  rules change; `references/play-overview.md` says how to check them on the day.

Work in this order. Each step ends when its reference's "Done when" holds.

1. `references/play-overview.md`: always read first. Who does what, what to find in the repo, what to ask, the
   decisions that are hard to undo, and rules about to start.
2. `references/play-artifacts.md`: read when you write the store texts, graphics, privacy policy, App content
   and Data safety answers, release notes or tester invitation.
3. `references/play-signing.md`: read when the app has no upload key yet, when the key goes into CI, or when a
   key is lost.
4. `references/play-bundle.md`: read before every upload. The release build, the bundle checks with their
   expected output, and the first-upload traps.
5. `references/play-console.md`: read when you write or answer questions about the steps in Play Console, from
   the account to production.
6. `references/play-handover.md`: read before you report. The template for the person's checklist.

For a single question, such as a lost upload key or a listing limit, read only the reference that covers it.

Use alongside: [github-cicd](../../github/github-cicd/SKILL.md) for release workflows, and, when installed,
`android-skills:play-policy-insights` for a policy audit and `android-skills:r8-analyzer` for keep rules.
