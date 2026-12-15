# Regression tests, JDK and debug diagnostics

## JVM tests for the budget

Run the Compose screens on the JVM with Robolectric, so the rules are checked without a phone. Add these as
test-only dependencies (`testImplementation`), with the Compose UI test artifacts from the Compose BOM.

- **Recomposition counts.** Render a screen with a counting provider for each fast-changing value, run the
  tick a fixed number of times, and assert each provider is read at most a small number of times. This fails
  when a body starts reading the fast value.
- **Frame-clock rate.** Run the paced loop against virtual time (`kotlinx-coroutines-test`) with a fake
  display that offers frames at 60 and at 120 Hz. Count the frames in one simulated second and assert at most
  the cap on both.
- **Clock writes.** Count the writes of a clock over a simulated second and assert about 30.
- **Hidden screens.** Assert a covered page is absent from the tree, and present when uncovered.
- **Built once.** Count the brush or path builds across several draws at one size; assert the count does not
  grow.
- **Last write.** Assert a paced clock's final value equals its target.

Keep each test on public behaviour and a fake boundary, as `unit-tests` describes. Test-only libraries must
not reach the APK. Check the runtime classpath for debug and release after adding one.

## Robolectric and SDK level

Robolectric runs only the SDK levels its JVM supports. If the build JDK cannot run the project's target SDK
under Robolectric, the test sets a lower SDK for those tests and says so in a comment. Do not lower the app's
target SDK to make a test run.

## Pin the JDK

Pin the JDK the build uses, in the project's documented setup, and check it before a test run. Some tests
depend on exact text output. For example, `Double.toString` changed in JDK 19, so a digest of printed numbers
passes on one JDK and fails on another. A test that hashes formatted output should name the JDK it was
recorded under.

## Debug-only diagnostics

Composition tracing and other diagnostics go in `debugImplementation` only.

- **Composition tracing.** Use `androidx.compose.runtime:runtime-tracing` with
  `androidx.tracing:tracing-perfetto` and `androidx.tracing:tracing-perfetto-binary`, all as
  `debugImplementation`. The binary artifact holds the native library the receiver loads; without it the
  receiver fails with an `UnsatisfiedLinkError`. Use a tracing-perfetto release that ships 16 KB-aligned
  native libraries; Android 15 and 16 flag a library aligned only to 4 KB with the 16 KB page-size
  compatibility dialog. Check each `.so` in the built debug APK: `zipalign -c -P 16 -v 4 app-debug.apk`
  (build-tools 35 or later) must pass, and the LOAD segments of the extracted `.so` files must show an
  alignment of 0x4000 or more (`readelf -lW`).
- **Enabling it from adb.** Send the `ENABLE_TRACING` broadcast to the debug app and read the result code the
  receiver reports. Treat anything other than success as a failure, and read the library's code list for the
  meaning of each.
- **Check the merged manifest.** After adding a debug dependency, read the debug merged manifest. It must not
  add `INTERNET`. A receiver it adds should be guarded by a permission, such as `DUMP`. Note any receiver that
  is exported without one; the composition-tracing library's receiver can be exported unguarded, so the debug
  build must not ship to users.
- **Check release.** The release build should contain none of these libraries or receivers.
