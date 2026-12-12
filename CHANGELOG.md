# Changelog

## 1.0.3

- Standardized application branding to `rl-tweaker` throughout the UI, Qt metadata, desktop launchers, installer and documentation.
- Existing installation paths, icon, configuration and safeguards remain unchanged.

## 1.0.2

- Added an anti-cheat disclaimer in the UI and README.
- Added startup blocking and one-second runtime shutdown monitoring for detected Rocket League sessions.
- Retained the prohibition on applying settings while the game is running, with an additional check immediately before writes.
- EAC-disabled exception deferred until actual session status can be verified; unknown sessions are blocked.

## 1.0.1

- Replaced the dynamic Writable/Read Only label and ON/OFF toggle with a single READ ONLY checkbox.
- Checked removes write permission bits when applied; unchecked restores owner write permission.
- Existing permission detection and Apply Settings behavior are unchanged.

## 1.0.0

- Initial repository publication.
- Added standalone installer for fresh installs and upgrades.
- Added isolated Python 3.13 environment using `uv`.
- Added PySide6 desktop application.
- Added timestamped INI backups before save.
- Added saved `TASystemSettings.ini` path persistence.
- Added Heroic and Steam manual path support.
- Added custom app icon for the UI, desktop shortcut, and application menu.
