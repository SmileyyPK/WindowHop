"""Builds the download: macOS (.app in a .zip) or Windows (.exe).

Usage (from the repository root):
    pip install -r requirements.txt pyinstaller pillow
    python packaging/build.py                # detects the platform
    python packaging/build.py macOS-Intel    # platform name used in the file name

The result is in dist/upload/, e.g. WindowHop-macOS-AppleSilicon.zip or WindowHop-Windows.exe.
On GitHub .github/workflows/release.yml does it after a version tag is pushed.
"""
from __future__ import annotations

import os
import platform
import re
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

# --- this app ----------------------------------------------------------------
APP_NAME = "WindowHop"
ENTRY = "packaging/entry.py"
BUNDLE_ID = "pl.smileyy.windowhop"
WINDOWED = True          # False: console program
MENU_BAR_APP = True      # macOS: menu bar only, no Dock icon
# Icon and fonts (Space Grotesk, JetBrains Mono with their OFL licences).
FONTS = Path(__file__).resolve().parent.parent / "windowhop" / "assets" / "fonts"
EXTRA_ARGS = ['--exclude-module', 'tkinter', '--collect-data', 'certifi',
              '--add-data', f'{FONTS.parent}{os.pathsep}windowhop/assets']
MAC_ARGS = []
WIN_ARGS = []
MAC_PLIST = {}
# -----------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
UPLOAD = DIST / "upload"
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"


def version() -> str:
    ref = os.environ.get("GITHUB_REF_NAME", "")
    if ref.startswith("v"):
        return ref[1:]
    match = re.search(r'__version__ = "([^"]+)"', (ROOT / "windowhop" / "__init__.py").read_text("utf-8"))
    return match.group(1) if match else "0.0.0"


def default_platform() -> str:
    if IS_WIN:
        return "Windows"
    if IS_MAC:
        return "macOS-AppleSilicon" if platform.machine() == "arm64" else "macOS-Intel"
    return "Linux"


def run(cmd, **kwargs) -> None:
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT, **kwargs)


def smoke_test(binary: Path) -> None:
    """Starts the packaged app in test mode: are all modules inside?"""
    env = dict(os.environ, SMOKE_TEST="1")
    run([binary], env=env, timeout=180)
    print("Packaged app test: OK", flush=True)


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else default_platform()
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.rmtree(ROOT / "build", ignore_errors=True)
    UPLOAD.mkdir(parents=True)
    # the version from the tag goes into the app
    (ROOT / "windowhop" / "_build_version.py").write_text(f'VERSION = "{version()}"\n', encoding="utf-8")

    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
            "--name", APP_NAME, "--icon", ROOT / "packaging" / "icon.png",
            "--specpath", ROOT / "build", *EXTRA_ARGS,
            "--windowed" if WINDOWED else "--console"]
    if IS_MAC:
        args += ["--osx-bundle-identifier", BUNDLE_ID, *MAC_ARGS]
        if not WINDOWED:
            args.append("--onefile")
    else:
        args += ["--onefile", *WIN_ARGS]
    run(args + [ROOT / ENTRY])

    if IS_MAC and WINDOWED:
        app = DIST / f"{APP_NAME}.app"
        smoke_test(app / "Contents" / "MacOS" / APP_NAME)
        plist_path = app / "Contents" / "Info.plist"
        info = plistlib.loads(plist_path.read_bytes())
        info.update({"CFBundleShortVersionString": version(), "CFBundleVersion": version(),
                     "NSHighResolutionCapable": True, **MAC_PLIST})
        if MENU_BAR_APP:
            info["LSUIElement"] = True
        plist_path.write_bytes(plistlib.dumps(info))
        # Info.plist changed, so sign again (local, ad-hoc signature).
        run(["xattr", "-cr", app])
        run(["codesign", "--force", "--deep", "--sign", "-", app])
        out = UPLOAD / f"{APP_NAME}-{target}.zip"
        run(["ditto", "-c", "-k", "--norsrc", "--keepParent", app, out])
    elif IS_MAC:
        binary = DIST / APP_NAME
        smoke_test(binary)
        run(["codesign", "--force", "--sign", "-", binary])
        out = UPLOAD / f"{APP_NAME}-{target}.zip"
        run(["ditto", "-c", "-k", "--norsrc", binary, out])
    else:
        exe = DIST / f"{APP_NAME}.exe"
        smoke_test(exe)
        out = UPLOAD / f"{APP_NAME}-{target}.exe"
        shutil.copy2(exe, out)
    print(f"\nDone: {out}  ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
