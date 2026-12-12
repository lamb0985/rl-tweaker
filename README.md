# Rocket League Tweaker

<img src="assets/rl-tweaker.png" alt="Rocket League Tweaker icon" width="180">

A small PySide6 desktop utility for editing a limited set of Rocket League `TASystemSettings.ini` values on Linux desktop environments such as Bazzite.

## Features

- Edits only these supported settings:
  - `AllowPerFrameSleep`
  - `AllowPerFrameYield`
  - `OneFrameThreadLag`
  - `UseVsync`
  - `CustomFPS`
- Creates timestamped backups before saving.
- Preserves a preferred `TASystemSettings.ini` path between launches.
- Supports manual selection of Heroic or Steam paths.
- Detects common Steam locations automatically when possible.
- Includes a custom app icon in the desktop shortcut, app menu, and UI header.
- Uses an isolated Python environment so system Python upgrades are less likely to break the app.

## Quick install

Run the installer directly from GitHub:

```bash
bash -c 'set -o pipefail; curl -fsSL https://raw.githubusercontent.com/lamb0985/rl-tweaker/main/install.sh | bash'
```

If `curl` is unavailable:

```bash
bash -c 'set -o pipefail; wget -qO- https://raw.githubusercontent.com/lamb0985/rl-tweaker/main/install.sh | bash'
```

## What the installer does

- installs or reuses `uv`
- installs a managed Python 3.13 runtime
- creates `~/.local/share/rl-tweaker/venv`
- installs PySide6 into that environment
- installs the application and icon assets under `~/.local/share/rl-tweaker`
- creates or updates:
  - `~/.local/bin/rl-tweaker`
  - `~/.local/share/applications/rl-tweaker.desktop`
  - `~/Desktop/rl-tweaker.desktop` (if your Desktop directory exists)
- refreshes the KDE application cache when `kbuildsycoca6` is available
- copies the installer log to the clipboard when possible

No root privileges are required.

## Installed layout

```text
~/.local/share/rl-tweaker/
├── app/
│   └── rl-tweaker.py
├── assets/
│   └── rl-tweaker.png
├── backups/
├── cache/
├── python/
├── venv/
└── settings.json
```

## Path persistence

The selected `TASystemSettings.ini` is remembered in:

```text
~/.local/share/rl-tweaker/settings.json
```

You do not need to click **Apply Settings** just to remember the selected file path.

## Running the app

After installation, launch it from:

- the application menu
- the desktop shortcut
- or the terminal:

```bash
rl-tweaker
```

You can also pass an explicit `TASystemSettings.ini` path on the command line:

```bash
rl-tweaker "/path/to/TASystemSettings.ini"
```

## Anti-cheat safeguard

Rocket League Tweaker is a standalone configuration editor and does not inject code, modify game memory, emulate inputs, automate gameplay or interfere with EAC. It refuses startup and automatically exits when a Rocket League process is detected. The process monitor runs every second. Configuration writes remain blocked while the game is running.

Epic supports an EAC-disabled offline mode, but the application cannot authenticate the actual EAC state on Linux/Proton. Therefore this version conservatively closes for all detected Rocket League sessions, including offline sessions. No EAC bypass or launch-option modification is performed. Process detection is best-effort, not a guarantee of detection or immunity from enforcement. This project is not endorsed by Epic Games, Psyonix or Easy Anti-Cheat.

[Official EAC guidance](https://www.epicgames.com/help/c-37599050/c-42869540/how-to-enable-easy-anti-cheat-for-rocket-league-a16737879)

## Notes

- This project is intended for Linux desktop use.
- The application refuses to apply changes while Rocket League appears to be running.
- File save operations are verified and backed up.
- The **READ ONLY** checkbox reflects the loaded file's permissions. Check it to remove all Unix write permission bits, or uncheck it to restore owner write permission. Click **Apply Settings** to commit the change. File replacement can still bypass these permissions.

## Development

Repository contents:

- `install.sh` – installer/updater
- `rl-tweaker.py` – application source
- `assets/rl-tweaker.png` – icon asset
- `requirements.txt` – Python dependency reference
- `CHANGELOG.md` – change history

## Disclaimer

Use at your own risk. This tool edits only a small, explicit subset of values in `TASystemSettings.ini`, but you should still keep backups and verify your results.
