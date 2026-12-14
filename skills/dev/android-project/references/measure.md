# Measuring the app on the phone

## The budget

Write the budget as a file the app's tooling reads, with one line per number:

| Number                     | Why it is there                                                       |
| -------------------------- | --------------------------------------------------------------------- |
| Foreground CPU (cores)     | Power. Set it from a measured run, then scale it with the frame rate. |
| Frames a second, idle      | A static screen needs no frames. Idle draws are waste.                |
| Frames a second, animating | Matches the cap the app chose; a 120 Hz screen must not draw more.    |
| Janky share                | Slow-frame share. Google Play vitals count UI frames over 16 ms.      |
| p50, p90, p99 frame time   | The tail is what the user feels. Use the vitals limits as a base.     |
| Frozen frames              | Google Play vitals count UI frames over 700 ms; the budget is zero.   |
| Background CPU ticks, 30 s | A backgrounded app should gain almost none.                           |

Every number has a source column in the spec: a platform rule, a measured baseline, or a judgment marked as
one. Changing a number means changing the budget file and the spec with the reason.

## Frames: gfxinfo

Reset the counters, use the app for a fixed time, then read them. Use the same screen each time.

```bash
adb -s "$S" shell dumpsys gfxinfo "$PKG" reset
# ... use the app for 60 s on the screen under test ...
adb -s "$S" shell dumpsys gfxinfo "$PKG"            # totals, janky %, p50/p90/p99, slow UI thread
adb -s "$S" shell dumpsys gfxinfo "$PKG" framestats # per-frame timing for the same window
```

Read "Number Slow UI thread" and "Number Frame deadline missed" together. Slow UI thread means the work ran on
the main thread; a missed deadline with a fast UI thread often means the render thread or the GPU is the
bottleneck.

## CPU: /proc ticks

Read the app's process ticks at the start and end of the same 60 s window:

```bash
PID=$(adb -s "$S" shell pidof "$PKG" | tr -d '\r')
adb -s "$S" shell cat /proc/$PID/stat    # fields 14 and 15 are utime and stime, in clock ticks
```

Cores used = (ticks gained) / (USER_HZ x seconds). USER_HZ is 100 on Android Linux; check with
`getconf CLK_TCK` where you can. Sample the main thread too with `top -H -p "$PID"` to see the split between
the main thread, the render thread and the background threads.

## Judge the cost per frame

Total cores can rise after a fix that draws more frames, and still be a win if each frame costs less. Compute
the cost per frame (cores divided by frames a second, or ticks divided by frames drawn) for each run and
compare those. Also compare the tail: a fix that cuts total cores can leave a few frames running long, so p99
and the janky share rise while the cores fall. Compare p99 and the janky share before and after each change,
not only the average. Report all the numbers, not one.

## Know what is on screen

A sample is worth nothing if it shows another tab or app. Before each sample, dump the screen and record the
top activity:

```bash
adb -s "$S" exec-out uiautomator dump /dev/tty
adb -s "$S" shell dumpsys activity activities | grep topResumedActivity
```

Note whether the user was tapping during the window. Idle and interaction samples are separate numbers.

## Traces

Use a Perfetto trace when the cause is not clear from the numbers, or when you need to know which composable
recomposed. Two facts matter: the app must be on screen during the trace, and composition tracing needs the
debug diagnostics from `tests.md`. Keep the trace config to a `track_event` data source and `linux.ftrace`
with `atrace_apps` set to the app's package.

## In-app sampling

For sampling on the user's own device, a debug-only flag in the feedback screen can start a 30 s sample: frame
timing from `JankStats`, process and main-thread CPU, and the tabs or screens shown. Write the sample with the
feedback note, in the same shape the recording tool prints from adb. Nothing leaves the phone, and the flag is
absent from release builds.

## Recording tool

A small script should compare each sample to the budget file and print pass or over for each number. It must
print missing for a number the sample lacks, so a partial sample cannot pass.
