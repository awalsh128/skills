# Google Play: the release bundle

Every cited page was read on 2027-01-01. Builds and phone checks follow
[android-dev-slim](../../../testing/android-dev-slim/SKILL.md).

## Before you build

1. **Version code:** set it higher than every code ever uploaded for this app, on any track. A used code is
   refused ([versioning](https://developer.android.com/studio/publish/versioning)). If you do not know the
   highest, the person reads it in **Test and release > Latest releases and bundles** [9859348]. The maximum
   is 2100000000 ([versioning](https://developer.android.com/studio/publish/versioning), [9859152]).
2. **Target SDK:** 36 or higher for phone apps. Wear OS and Automotive need 35, TV and XR 34 [11926878].
3. **Release build type:** `isDebuggable = false`, no `applicationIdSuffix`, no debug signing, R8 on
   (`isMinifyEnabled = true` and `isShrinkResources = true`, or `optimization { enable = true }` from Android
   Gradle plugin 9.3,
   [app optimization](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization)).
4. **Test and developer tools out:** search the release sources and dependencies for debug menus, leak
   detectors, tracing libraries, test accounts, staging servers and verbose logging. Move them to the debug
   build type.

Done when each of the four has a file and line, or a command's output, behind it.

## Build

```bash
./gradlew :app:bundleRelease
ls -l app/build/outputs/bundle/release/
```

The bundle is unsigned unless signing is configured. Keep `app/build/outputs/mapping/release/mapping.txt` with
each released version, outside git, since the next build overwrites it
([troubleshooting](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization)).

## Check the bundle

Needs `java` with its JDK tools, `readelf`, `unzip`, and the `bundletool` jar from the repository linked on
Google's [bundletool page](https://developer.android.com/tools/bundletool). Save this as `check-bundle.sh` in
a scratch folder. It only reads the bundle and needs no key.

```bash
#!/usr/bin/env bash
# Usage: BUNDLETOOL_JAR=/path/bundletool-all.jar bash check-bundle.sh app-release.aab
set -euo pipefail
aab=$1
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
bt() { java -jar "$BUNDLETOOL_JAR" "$@"; }
attr() { bt dump manifest --bundle="$aab" --xpath="$1"; }

echo "valid:        $(bt validate --bundle="$aab" >/dev/null && echo yes)"
echo "package:      $(attr /manifest/@package)"
echo "version code: $(attr /manifest/@android:versionCode)"
echo "version name: $(attr /manifest/@android:versionName)"
echo "target SDK:   $(attr /manifest/uses-sdk/@android:targetSdkVersion)"
echo "debuggable:   $(attr /manifest/application/@android:debuggable)"
echo "test only:    $(attr /manifest/application/@android:testOnly)"
echo "permissions:"
attr /manifest/uses-permission/@android:name
attr /manifest/uses-permission-sdk-23/@android:name
echo "signature:    $(jarsigner -verify "$aab" | grep -m1 -oE 'jar verified|jar is unsigned')"
echo "signer:       $(keytool -printcert -jarfile "$aab" | grep -m1 -E 'Owner:|Not a signed')"

unzip -q "$aab" -d "$dir"
echo "zip alignment: $(bt dump config --bundle="$aab" | grep -o 'PAGE_ALIGNMENT_[0-9A-Z]*' || echo 'not set')"
echo "64-bit native libraries:"
find "$dir" -path '*/lib/*64*/*.so' | while read -r so; do
  low=$(readelf -lW "$so" | awk '$1 == "LOAD" { print $NF }' | while read -r a; do echo $((a)); done | sort -n | head -1)
  if [ "$low" -ge 16384 ]; then verdict=ok; else verdict=BAD; fi
  echo "  $verdict ${so#"$dir"/}"
done
echo "build-machine paths:"
grep -rlF "$HOME" "$dir" || echo "  none"
```

```bash
BUNDLETOOL_JAR=/path/to/bundletool-all.jar bash check-bundle.sh app/build/outputs/bundle/release/app-release.aab
```

Run it on the unsigned bundle, and again on the signed one before the person uploads it. Java may print
`WARNING` lines; ignore those, not errors.

| Line                      | Expected                                                     | Otherwise                                                                                     |
| ------------------------- | ------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| `valid`                   | `yes`                                                        | Stop. Read bundletool's error above it.                                                       |
| `package`                 | the agreed application ID, with no `.debug`                  | Stop. Wrong variant.                                                                          |
| `version code`            | higher than every code uploaded before                       | Raise it and rebuild.                                                                         |
| `version name`            | the version users should see                                 | Fix and rebuild.                                                                              |
| `target SDK`              | `36` or higher (phone)                                       | Stop.                                                                                         |
| `debuggable`, `test only` | empty or `false`                                             | Stop. Wrong variant or build type.                                                            |
| `permissions`             | only permissions you can explain                             | Find the library in the merge log. Remove with `tools:node="remove"`, then test what used it. |
| `signature`               | `jar is unsigned` before signing, `jar verified` after       | Read these words, not the exit code: `jarsigner` exits 0 for an unsigned file too.            |
| `signer`                  | `Not a signed jar file` before; `Owner: CN=<app name>` after | `CN=Android Debug`: stop, it is debug-signed.                                                 |
| `zip alignment`           | `PAGE_ALIGNMENT_16K` when native libraries are listed        | Update the Android Gradle plugin to 8.5.1 or higher.                                          |
| `64-bit native libraries` | every line `ok`, or no lines                                 | `BAD`: update the SDK that ships it, or build with NDK r28 or higher.                         |
| `build-machine paths`     | `none`                                                       | Open each match. A home path can publish a user name.                                         |

Two permissions are harmless extras from AndroidX: `<application ID>.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`
and a mention of `android.permission.DUMP`. Any new permission can change a store answer, so compare the list
with the last release and with `app-content.md`.

The library check reads the 16 KB rule from Google's
[page sizes](https://developer.android.com/guide/practices/page-sizes): every `LOAD` segment at 2**14 (0x4000)
or more. It does not cover RELRO alignment, which Android Studio's **Build > Analyze APK** shows. Without
`readelf` (macOS), run the NDK's `llvm-objdump -p <lib>.so | grep LOAD` on each library and look for `2**14`
or higher.

Done when every line matches the Expected column, twice: unsigned, then signed.

## Run the release build on the phone

R8 can break code that debug builds never show, so run the release bundle once before any tester gets it. This
needs no upload key: without key flags, bundletool signs the copy with the local debug key
([bundletool](https://developer.android.com/tools/bundletool)).

1. Look for an installed copy: `adb -s "$S" shell pm list packages -i com.example.app`. If one is there, its
   signature may differ and the install then fails. Stop and ask: uninstalling erases the app's data.
2. Build for that phone and install:

   ```bash
   java -jar "$BUNDLETOOL_JAR" build-apks --bundle=app-release.aab --output=app.apks \
     --connected-device --device-id="$S"
   java -jar "$BUNDLETOOL_JAR" install-apks --apks=app.apks --device-id="$S"
   ```

3. Walk every main path: first start, sign-in, save and reopen, purchases, notifications, sharing.
4. Read the crash log. `ClassNotFoundException` or `NoSuchMethodException` points to a missing keep rule.

Done when every main path worked with no crash, and the record says which version code ran on which phone. If
no phone is available, write "release build not run on a phone" in the hand-over and make it a step before
upload.

## First-upload traps

- **Debug-signed:** Google says Play does not accept it
  ([app signing](https://developer.android.com/studio/publish/app-signing)).
- **Debuggable:** Google says to ship with it off
  ([android:debuggable](https://developer.android.com/privacy-and-security/risks/android-debuggable)). That
  Play Console refuses it is not confirmed, so do not rely on Play to catch it.
- **`.debug` in the ID:** nothing found says Play refuses it. It counts as a different app, and the wrong ID
  is then permanent.
- **16 KB native libraries:** apps that target API 35 or higher must support them, and updates without support
  are blocked from February 1, 2027. No separate date for new apps is given; treat it as required now
  ([page sizes](https://developer.android.com/guide/practices/page-sizes)).
- **A phone with a copy from elsewhere:** a debug or upload-key build cannot update to Play's copy, because
  Google's key signs that one. Uninstalling the old copy erases its data
  ([app updates](https://developer.android.com/google/play/app-updates)). Export or back up first. This
  includes the copy from the phone check above.

[9859348]: https://support.google.com/googleplay/android-developer/answer/9859348
[9859152]: https://support.google.com/googleplay/android-developer/answer/9859152
[11926878]: https://support.google.com/googleplay/android-developer/answer/11926878
