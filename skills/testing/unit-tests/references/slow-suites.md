# Slow or redundant suites

Read this when the task is to make existing tests faster or fewer. The goal is the same checks in less time,
so the work starts and ends with a measurement. The core rules in `SKILL.md` still apply.

Build settings and limits on heavy runs belong to the repo or the build tool's own guide; for Gradle in an
Android project, use `android-dev-slim` alongside this file.

## 1. Measure

Before any edit, run the whole suite once, uncached, and keep two things: the time on the clock, and the
runner's own per-test results (JUnit XML, `pytest --durations=0 --junit-xml`, `go test -json`, a JSON
reporter) with every test's name and outcome. They rank the work now and prove it at the end.

- **Summed test time is not time on the clock.** When work runs in parallel, only shortening the longest chain
  (the slowest file on one worker, a step the others wait for) shortens the run.
- **The first test in a process carries the start-up** of the framework and the code it loads. Time it again
  behind another test before you call it slow.
- **Setup may be missing from the per-test times.** Compare their sum with the process's time, and count how
  often each expensive call runs against how many distinct inputs it gets.

## 2. Cut, largest cost first

Make one kind of change at a time, time it, and keep it only when it saves time worth its complexity.

- **Work computed again for the same inputs.** Compute it once and share it when it is all of these: slow as
  measured, deterministic, and not itself what the test repeats on purpose (a determinism check needs both
  runs). Share it read-only, or hand each test a copy. Compute it on first use, keyed by every input, so any
  test still runs alone, and keep the inputs visible in each test (`reportFor({ days: 365, seed: 7 })`). Keep
  it in memory, in the narrowest scope that covers its users; a result saved between runs can hide a change in
  the code.
- **Redundant tests.** Two tests are redundant when every fault that fails one also fails the other; covering
  the same lines is not enough. Limits, regression tests and different inputs that take different paths stay.
  Before removing a test, break the behavior it guards and see a remaining test fail, then restore the code.
- **Tests that assert nothing.** Add the missing assertion, or move an artifact-only run to its own command
  and say how to run it. It did still fail on a crash, so keep a check for that where nothing else covers the
  code.
- **Real waiting.** Replace it as `concurrency.md` says.
- **Separate processes.** Find out why a test has its own process before you merge it into another. With
  static state that is set only once, the tests that run later can pass without checking anything. Keep the
  isolation unless each merged test still fails when its own behavior is broken, in any order.
- **More workers.** Try this after the cuts above, within the limits the machine or repo sets, once you know
  the tests share no files, ports or static state. Each worker adds start-up and memory, so measure it.

## 3. Prove nothing was lost

Run the full suite again, even where CI is the gate, since the comparison needs it. Done when all of these
hold:

- The names and counts match the baseline, and every difference is one you can account for by name.
- The diff leaves expected values, tolerances, limits, input sizes and iteration counts as they were, and adds
  no skips or retries.
- Each test that now shares a result passes alone and in a different order.
- After a change to workers or processes, the full suite passes three times in a row.

Report the time on the clock before and after each change, including the ones you dropped, and list every test
removed, merged or moved with the test that now covers it.
