<div align="center">

<img src="assets/icon.svg" width="120" alt="WindowHop icon">

# 🪟 WindowHop

**Save your window layouts and hop between them with one shortcut.**

Arrange the windows for one task, save them as a workspace, and get all of them back later: same places, same sizes,
the same window in front.

[![release](https://img.shields.io/github/v/release/SmileyyPK/WindowHop?color=ff2a3d&label=release)](https://github.com/SmileyyPK/WindowHop/releases/latest)
![systems](https://img.shields.io/badge/systems-Windows%20%7C%20macOS-1c1c1f)
![languages](https://img.shields.io/badge/languages-English%20%7C%20Polski-1c1c1f)
![internet](https://img.shields.io/badge/internet-only%20for%20updates-1c1c1f)
[![tests](https://github.com/SmileyyPK/WindowHop/actions/workflows/tests.yml/badge.svg)](https://github.com/SmileyyPK/WindowHop/actions/workflows/tests.yml)
[![licence](https://img.shields.io/badge/licence-MIT-1c1c1f)](LICENSE)

More apps: **https://smileyypk.github.io/**

<img src="assets/screenshots/map.jpg" width="820" alt="The map with five workspaces">

</div>

## At a glance

| Keys | What they do |
|---|---|
| **Ctrl + Alt + W** (⌃ ⌥ W) | Open WindowHop from anywhere (you can change it) |
| **Enter** | Switch to the selected workspace |
| **← ↑ ↓ →** or typing | Choose a workspace, or find it by name or app |
| **Ctrl + 1…9** (⌘ 1…9) | Switch to a workspace by number |
| **Ctrl + N** (⌘ N) | Save this desktop as a new workspace |
| **Ctrl + Z** (⌘ Z) | Undo the last switch |
| **Ctrl + E** (⌘ E) | Edit the selected workspace |
| **Tab** | Change between the map and the list |

The keys below the first row work while the WindowHop window is open.

**Contents:** [Features](#-features) · [Download](#-download) · [First start](#-first-start) · [How to use it](#-how-to-use-it) ·
[Settings](#-settings) · [What it cannot do](#-what-it-cannot-do) · [Privacy](#-privacy) · [Troubleshooting](#-troubleshooting) ·
[Building from source](#-building-from-source) · [How it works](#-how-it-works) · [Uninstalling](#-uninstalling) · [Licence](#-licence)

## ✨ Features

| | Feature | Description |
|---|---|---|
| 🗺️ | **Map** | Every workspace is an island with a miniature of its layout. Drag islands where you like; they stay there. |
| ↩️ | **Undo** | One key brings back the desktop from before the switch. The last 20 switches can be undone. |
| 🖥️ | **Monitors** | Each set of monitors keeps its own layout. Unplug a monitor and its windows move onto the screen you have. |
| 🧠 | **Remembers changes** | Move a window, leave, come back: it is where you left it. |
| 🔎 | **Honest matching** | After an app restarts, windows are recognised by their titles. When the match is not certain, WindowHop says so and lets you choose. |
| 🧹 | **Clear desktop** | Windows from outside the workspace are minimized. You can turn this off. |
| 🛟 | **Closes nothing** | WindowHop only moves, minimizes and shows windows. |

## 📦 Download

| System | File |
|---|---|
| Windows 10 / 11 | [WindowHop-Windows.exe](https://github.com/SmileyyPK/WindowHop/releases/latest/download/WindowHop-Windows.exe) |
| macOS · Apple Silicon | [WindowHop-macOS-AppleSilicon.zip](https://github.com/SmileyyPK/WindowHop/releases/latest/download/WindowHop-macOS-AppleSilicon.zip) |
| macOS · Intel | [WindowHop-macOS-Intel.zip](https://github.com/SmileyyPK/WindowHop/releases/latest/download/WindowHop-macOS-Intel.zip) |

You can also install it as a module of [SmileyyHub](https://github.com/SmileyyPK/SmileyyHub).

## 🚀 First start

**Windows:** open the file. If SmartScreen appears, choose *More info → Run anyway* (the app is not signed with a paid certificate).

**macOS:**
1. Unzip and move WindowHop to Applications.
2. Open it. If macOS blocks it, go to *System Settings → Privacy & Security* and choose *Open Anyway*.
3. WindowHop asks for the **Accessibility** permission, because macOS lets an app move other windows only with it.
   Choose *Open System Settings* and turn on the switch next to WindowHop.

WindowHop then lives in the menu bar (macOS) or the notification area (Windows).

## 🧭 How to use it

1. Open the apps you need for one task and arrange their windows.
2. Press **Ctrl + Alt + W** and choose **Save this desktop**. Name it and untick the windows that do not belong.
3. Do the same for another task. A window may belong to several workspaces and have a different place in each.
4. Press **Ctrl + Alt + W** and **Enter** to hop. The workspace you are not in is already selected, so with two of them
   the same keys take you there and back.

<img src="assets/screenshots/new-workspace.jpg" width="420" alt="Saving a new workspace">

To change a workspace, select it and choose **Edit**: rename it, add or remove windows, or save the positions the windows
have now. Right-click an island for the same actions.

## ⚙ Settings

| Setting | Default | What it does |
|---|---|---|
| Language | English | English or Polish |
| Shortcut | Ctrl + Alt + W | Click and press the new keys |
| Switch directly with Ctrl + Alt + 1…9 | off | Hops without opening the window |
| Minimize the other windows | on | On macOS, apps without any window in the workspace are hidden, which is faster |
| Remember moved windows | on | Saves the layout when you leave a workspace |
| Turn off animations | off | Also off when the system asks for reduced motion |
| Start when I log in | off | Starts in the background |

## 🚧 What it cannot do

- **Open closed apps.** Windows that are not open are listed after the switch; the others still move.
- **Reach other desktops.** It works on the current desktop (Space on macOS, virtual desktop on Windows), because the systems
  offer no public way to move windows between them.
- **Move full-screen windows** on macOS.
- **Move programs running as administrator** on Windows.

## 🔒 Privacy

WindowHop reads window positions, titles and app names. It never reads what is inside the windows and takes no screenshots.
Workspaces are saved only on your computer. The internet is used only to ask GitHub whether there is a new version.

| System | Files |
|---|---|
| Windows | `%APPDATA%\WindowHop` |
| macOS | `~/Library/Application Support/WindowHop` |

## 🩹 Troubleshooting

| Problem | What to do |
|---|---|
| macOS: WindowHop asks for the permission after an update | macOS ties the permission to one exact build. Turn the switch on again. If it is already on, remove WindowHop from the list with − and add it again. |
| The shortcut does nothing | Another app uses it. Click the WindowHop icon and choose a different one in the settings. |
| A window is a bit larger than saved | The app has its own smallest size. |
| The wrong browser window moved | Edit the workspace and pick the right window from the list next to it. |

## 🛠 Building from source

Python 3.10 or newer:

```bash
git clone https://github.com/SmileyyPK/WindowHop.git && cd WindowHop
python -m pip install -r requirements-dev.txt
python -m windowhop                # run it
python -m pytest                   # unit tests, no real windows are touched
python tests/live.py               # 20 real switches with windows the test opens itself
python packaging/build.py          # .app in a .zip, or .exe, in dist/upload/
```

## 🧩 How it works

```
windowhop/
├── backend/        what the system can do with windows
│   ├── macos.py    Accessibility API
│   └── windows.py  WinAPI
├── geometry.py     monitors, and positions as fractions of a screen
├── model.py        workspaces and their file (with a backup copy)
├── match.py        which open window a saved one means
├── engine.py       switching and undo
├── hotkeys.py      global shortcuts
└── ui/             map, list, editor, settings
```

A switch first moves the windows of the workspace, checks that they arrived and tries again if an app ignored the request,
then brings them to the front and only at the end clears the rest away. Every app is handled in its own thread, so one that
does not respond cannot hold up the others.

**Releasing:** push a tag such as `v1.0.1`; `release.yml` builds the packages and publishes them.

## 🗑 Uninstalling

Turn off *Start when I log in*, quit WindowHop, delete the app and the folder from the [Privacy](#-privacy) section.

## 📄 Licence

[MIT](LICENSE)

---

<div align="center">Made by Smileyy · more apps at <a href="https://smileyypk.github.io/">smileyypk.github.io</a></div>
