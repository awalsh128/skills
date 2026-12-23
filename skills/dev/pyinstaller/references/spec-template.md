# Spec template

An annotated spec for an app called `mytool`, laid out as:

```
mytool.spec
requirements.txt        pins pyinstaller and pyinstaller-hooks-contrib with the app's dependencies
hooks/                  project hooks, hook-<full.import.name>.py
src/mytool/__main__.py  entry point
src/mytool/bundle.py    resource helper, below
src/mytool/templates/   package data
config/defaults.json    data read through the resource helper
```

The argument lists follow the templates `pyi-makespec` writes in PyInstaller 6.22.3; arguments left at their
defaults are written out so a reader sees them. Regenerate with `pyi-makespec` on a newer release and compare
before copying this. Paths in `datas`, `binaries` and `hookspath` are relative to the spec file's folder.

## One folder (default)

```python
# -*- mode: python ; coding: utf-8 -*-
# Build with: pyinstaller --clean --noconfirm mytool.spec
from PyInstaller.utils.hooks import collect_data_files

a = Analysis(
    ["src/mytool/__main__.py"],
    pathex=["src"],
    binaries=[],
    # (source, dest_dir): dest_dir mirrors where the code looks for the file.
    datas=[
        ("config/defaults.json", "config"),
        *collect_data_files("mytool"),
    ],
    # Modules imported by name at run time (importlib.import_module), which analysis cannot see.
    hiddenimports=[],
    hookspath=["hooks"],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="mytool",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    # makespec writes True unless --noupx; False keeps the build free of an optional external tool.
    upx=False,
    # False only for a GUI app (--windowed).
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    # macOS only. None builds for the running architecture.
    target_arch=None,
    # macOS only. None signs ad hoc; a Developer ID identity needs the person's credentials, so ask first.
    codesign_identity=None,
    entitlements_file=None,
    # Windows only, both optional. icon takes a list of .ico paths; version takes a version resource
    # file such as the one pyi-grab_version writes.
    icon=None,
    version=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="mytool",
)
```

The output is `dist/mytool/`, holding the `mytool` executable and an `_internal` folder with everything else.
The warnings file is `build/mytool/warn-mytool.txt`, named after the spec.

## One file

Only when a single file is a requirement. Drop `COLLECT`, pass the binaries and data to `EXE` and remove
`exclude_binaries`:

```python
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="mytool",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    # The remaining arguments are the same as in the one-folder EXE above.
)
```

The output is `dist/mytool` (`dist/mytool.exe` on Windows).

## Resource helper

Package data is best read with `importlib.resources.files('mytool') / 'templates' / 'page.html'`, or relative
to the module's own `__file__`; PyInstaller sets both up inside the bundle. Use one helper for files outside a
package, such as `config/defaults.json` above, and call it everywhere instead of checking `sys._MEIPASS` in
each module.

```python
"""Locates data files bundled with mytool, whether frozen by PyInstaller or run from source."""

import sys
from pathlib import Path

# From source, bundled files sit under the project root: src/mytool/bundle.py is two levels below it.
_SOURCE_ROOT = Path(__file__).resolve().parents[2]


def bundle_path(relative: str) -> Path:
    """Return the absolute path of a bundled data file.

    `relative` is the file's path under the bundle root, which is the spec's `dest_dir` joined with the file
    name, for example `config/defaults.json`. In a PyInstaller build the root is `sys._MEIPASS`: the
    `_internal` folder in one-folder mode, or the temporary unpack folder in one-file mode. The path is not
    checked for existence.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative
    return _SOURCE_ROOT / relative
```

Files the user places beside the executable are not bundled: find them with `Path(sys.executable).parent` when
frozen.
