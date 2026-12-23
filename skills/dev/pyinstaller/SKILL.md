---
name: pyinstaller
description:
  Use when the task builds, changes or debugs a PyInstaller build of a Python script or app (a .spec file, a
  frozen executable, a missing module or data file at run time), or the user says "pyinstaller". Not for
  Python code style (use code-design), CI workflow files (use github-cicd) or other packagers such as Nuitka,
  py2exe or Briefcase.
---

# pyinstaller

Freeze a Python app with PyInstaller so the binary behaves like the source. A frozen build fails in ways unit
tests don't catch: the build passes, then the binary dies on a missing import or data file. Use `code-design`
for the app's own code and `github-cicd` for any workflow file.

## Verification status

Checked on 2026-12-22 against the PyInstaller 6.22.3 manual (pyinstaller.org/en/stable) and that tag's spec
templates; the latest `pyinstaller-hooks-contrib` on PyPI was 2026.11. Verified: every flag, spec argument,
path and runtime attribute named here. Not in the manual, so treat as common experience: that one-file builds
are flagged by antivirus more often than one-folder builds. Flags change between releases; when one matters,
run `pyinstaller --help` in the build environment.

## 1. The spec file is the source of truth

Commit `<app>.spec` and build from it: `pyinstaller --clean --noconfirm <app>.spec`. Generate the first one
with `pyi-makespec` (same options as `pyinstaller`), then edit the spec, not a long command line. Options that
only shape the spec (`--onefile`, `--add-data`, `--hidden-import`) stop the build with an error when given
with a spec; set them in the spec instead. `references/spec-template.md` has an annotated one-folder spec, the
one-file variant and the resource helper.

## 2. Pinned, clean build

Pin `pyinstaller` and `pyinstaller-hooks-contrib` in the repo's requirements file next to the app's own
dependencies. Build in a fresh virtual environment that holds only those, so nothing undeclared is bundled and
the bundle matches what CI builds. `--clean` drops PyInstaller's cache; use it for every release build.

## 3. One folder by default

One folder (`--onedir`, PyInstaller's default; `COLLECT` in the spec) starts faster and is easier to debug.
Use one file (`--onefile`) only when a single file is a requirement, and say what it costs: it unpacks to a
`_MEIxxxxxx` temp folder at every start, so it starts more slowly, and a crashed or killed run leaves that
folder behind. Get the one-folder build working first. Since PyInstaller 6.0 the supporting files sit in an
`_internal` folder beside the executable (`--contents-directory` changes it), and POSIX builds use symlinks,
so archive and copy them with tools that keep symlinks (`zip -y`, `cp -R`).

## 4. Resource paths

- List every bundled file under `datas` as `(source, dest_dir)`, where `dest_dir` mirrors the folder the code
  expects it in. Use `collect_data_files('<package>')` for a package's own data.
- Read bundled files relative to the module's `__file__` or with `importlib.resources`. PyInstaller sets
  `__file__` inside the bundle, and its manual prefers it to `sys._MEIPASS`.
- Never read a bundled file relative to the working directory or `sys.argv[0]`; both depend on how the user
  launched the app.
- When code outside a package needs the bundle root, use one helper (in the spec template) that returns
  `sys._MEIPASS` when `sys.frozen` is set and the source folder otherwise. Don't scatter `_MEIPASS` checks.
- Files the user keeps beside the executable live next to `sys.executable`, not in the bundle.

## 5. Missing modules

When the binary fails with `ModuleNotFoundError` or `ImportError`, read
`build/<spec name>/warn-<spec name>.txt` first; most of its entries are harmless, so look for the failing
module. If it isn't there, the import is hidden (`importlib.import_module`, `__import__`, a C extension): put
`('v', None, 'OPTION')` in the list after `a.scripts` in `EXE` (the spec form of `--debug=imports`, which a
spec build rejects), rebuild, run the binary and read which module fails. Fix it once, in the spec or a hook,
not by guessing imports one at a time:

- `hiddenimports=[...]` for a few named modules, or `collect_submodules('<package>')` for a plugin package.
- A hook file `hooks/hook-<full.import.name>.py`, listed with `hookspath=['hooks']`, when the fix belongs to a
  dependency. Check `pyinstaller-hooks-contrib` for an existing hook first; upgrading it is often the fix.

`build/<spec name>/xref-<spec name>.html` shows which import pulled a module in. Troubleshooting for data
files, shared libraries, start-up and size is in `references/troubleshooting.md`.

## 6. Entry point

- When the app or a dependency uses `multiprocessing`, call `multiprocessing.freeze_support()` first under
  `if __name__ == '__main__':`, before any multiprocessing use, on every OS. Without it the frozen app can
  respawn itself in a loop. Move it above imports that start processes or parse arguments on import.
- Set `console=False` (`--windowed`) only for GUI apps. In a Windows no-console build `sys.stdout` and
  `sys.stderr` are `None`, so guard writes to them.

## 7. No cross-compiling

PyInstaller is not a cross-compiler: build the Windows app on Windows, the macOS app on macOS and the Linux
app on Linux, each in its own environment. For several platforms, build in a CI matrix with one job per OS;
the workflow belongs to `github-cicd`. This skill says only what each job runs: install the pinned
requirements, build from the spec, smoke-test the binary and upload the bundle.

## 8. Smoke-test the binary

After every build run the built executable once, with `--version` or a self-check command that touches each
bundled data file and lazily imported module, from a different working directory and without the source venv
on the path. Unit tests run against source and don't prove the bundle. If the app has no such command, add
one.

## 9. Platform details

- **Windows:** icon with `icon=` (`--icon`), version resource with `version=` (`--version-file`); the
  `pyi-grab_version` and `pyi-set_version` tools make and apply the version file.
- **macOS:** choose `target_arch` (`x86_64`, `arm64` or `universal2`; the default is the running
  architecture). Without an identity PyInstaller signs ad hoc. Distribution needs three steps: sign with a
  Developer ID identity (`codesign_identity=`, plus `entitlements_file=` if needed), notarize with Apple, then
  staple the ticket. Each needs the person's Apple credentials: ask first, never handle the credentials, and
  point to Apple's notarization docs and PyInstaller's macOS feature notes for the commands.

## 10. Finishing

Report the PyInstaller version, the mode (one folder or one file), the bundle size (`du -sh dist/<name>`), the
smoke-test command and its result, and anything left unverified.
