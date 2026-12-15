# Battery

Battery drain follows CPU work and wakeups, so the CPU budget in `measure.md` is the first check. Battery
level moves too slowly for a 60 s sample to show a change, so measure the work that drains it instead.

## What drains it

- **Per-vsync work.** An animation or clock that does work on every frame costs CPU on every frame drawn. A
  120 Hz screen draws twice as many frames as a 60 Hz one. The fixes are in `compose.md`.
- **Frames on an unseen screen.** A frame loop that keeps running behind a covered or off-screen page draws
  for nobody. Stop it when its screen leaves composition, and restart it on return.
- **Background wakeups.** Timers, polling loops and held wake locks keep the CPU awake while the app is in the
  background. Background CPU in the budget should be close to zero.
- **Screen-on flags.** `FLAG_KEEP_SCREEN_ON` keeps the display powered while its window is shown. Set it only
  on the screen that needs it, and only while that screen is shown.

## How to check it

Reset the batterystats counters, use the app for the window, then read the app's entries:

```bash
adb -s "$S" shell dumpsys batterystats --reset
# ... use the app for 60 s, or leave it in the background, as the sample needs ...
adb -s "$S" shell dumpsys batterystats "$PKG"
```

Read the app's section for wake locks, alarms and jobs held during the window. The power figures in that
output are estimates from the phone's power profile, so compare runs on the same phone and do not quote them
as measured current.

Compare CPU per frame before and after a change, as `measure.md` describes. A fix that lowers CPU per frame
lowers the per-vsync drain. The batterystats wake-lock and alarm lines show the background part.

## Rule

Stop animations and frame loops when their screen is not visible. Keep background work to what the user needs,
and note in a comment why each wakeup is there.
