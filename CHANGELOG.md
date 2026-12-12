# Changelog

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
