# Compose rendering and frame cost

Each rule names the failure it prevents and how to check it.

## Frame clocks and animation

- **Cap the writes of a per-frame state.** A clock or animation that writes a state on every vsync recomposes
  and redraws every vsync. For progress bars or counters, write about every 33 ms (about 30 a second); the eye
  cannot tell the difference. Check: count the writes in a 10 s window.
- **Cap the frame rate on high-refresh screens.** On a 120 Hz screen, `withFrameNanos` runs at 120 a second.
  Use a paced loop that sleeps out the rest of each 16.7 ms slot before asking for the next frame. A 60 Hz
  screen then changes nothing, and a 120 Hz screen draws half as many frames.
- **Avoid `rememberInfiniteTransition` for always-on effects.** It asks for a frame at every vsync. A paced
  loop that sets the value at each capped frame gives the same curve.
- **Give the final value on the last write.** A paced clock that stops at its last write must write the target
  value then, so the state lands where the logic expects, rather than a frame short.
- **Count every source.** The main clock is only one. Tap rings, glows, bursts and labels each ask for frames.
  Route each through the same capped loop. Check: a debug counter of frames requested per source.
- **Stop what is not visible.** A scene or clock that is not on screen should not run its frame loop. Stop it
  when its screen leaves composition and restart it on return.

## Recomposition

- **Read rarely-changing values in composition.** A value that changes once a minute can be read in the body.
- **Read fast-changing values in the draw or layout phase.** A value that changes every tick should be read in
  the `drawWithCache`, `drawBehind` or `Modifier.offset { }` lambdas, so only the draw or layout phase reruns,
  not the composition.
- **Use `derivedStateOf` for a body that reads a fast value but needs only a slow one.** The screen body reads
  a slow-changing set or flag through `derivedStateOf`, so it recomposes when that value changes, not on every
  tick. The rows that show the fast numbers read them themselves and recompose alone.
- **Pass providers, not values, to big screens.** A parent that takes a fast-changing value as a parameter
  recomposes its whole subtree per change. Passing a lambda that reads the value moves the read down to the
  part that shows it.
- **Check:** a test that counts recompositions of each screen while the tick runs (see `tests.md`).

## Hidden screens

- **Do not compose what is covered.** A tab page behind a full-screen overlay should not compose while the
  overlay is open. Keep its scroll position in state above the page so it comes back where it was left.
- **Check:** a test that the page is absent while covered and present when not.

## Draw-phase allocation

- **Build brushes, paths, colours and shaders once.** Use `remember` or `drawWithCache` for objects that
  depend only on size or theme. Draw code then reuses them.
- **Split static and moving layers.** Draw a static backdrop once in its own layer and animate only the moving
  layer on top. A moving layer should not force the backdrop to redraw.
- **No new lists or objects per frame in draw code.** Allocation per frame drives garbage collection and jank.
- **Check:** a test that a built-count stays the same across many draws, and a review of the draw lambdas.
