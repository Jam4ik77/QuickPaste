# QuickPaste

A text template manager for Windows. Press a hotkey, a menu of your templates pops up at the cursor, pick one, and the text is pasted right where you were typing.

Interface languages: **English** and **Russian** (auto-detected from Windows, can be switched in the tray menu). Russian version of this file: [README.ru.md](README.ru.md).

## Features

- Popup menu of templates triggered by a hotkey (default: `Ctrl+Shift+Space`)
- Quick selection with a number or letter key: hotkey → `1` → done
- Optional per-template hotkeys for instant paste, no menu needed
- Built-in editor: add, edit, duplicate, delete, and reorder templates by dragging
- "New from clipboard": save whatever you just copied as a template in seconds
- Lives in the system tray, with optional autostart with Windows
- Your previous clipboard content is restored after pasting

## Installation

**Ready-made exe:** download `QuickPaste.exe` from the [Releases](../../releases) page and run it.

**From source:**

```
pip install -r requirements.txt
pythonw quickpaste.pyw
```

**Build the exe yourself:** run `build.bat`. The result is `dist\QuickPaste.exe`.

## Usage

- Tray icon: double-click opens the editor for templates and hotkeys; right-click for autostart, language, and quit.
- In the popup menu every item has a quick-select key. `E` opens the editor, `N` creates a new template from the clipboard.
- In the editor, click a hotkey field and press the combination you want. Backspace clears it.
- Allowed combinations: at least one of `Ctrl` / `Alt` / `Shift` plus a letter, digit, `F1`-`F12`, Space, Enter, Insert, or `` ` ``. Avoid combinations with `Alt` alone, as they can activate the menu bar of the target app.

Data is stored in `%APPDATA%\QuickPaste\templates.json`.

## Known limitations

- To paste into apps running as administrator, QuickPaste must also be run as administrator.
- Antivirus or SmartScreen may flag the unsigned PyInstaller exe. This is a false positive; you can build the exe yourself with `build.bat`.

## Releases via GitHub Actions

```
git tag v1.0.2
git push --tags
```

The workflow in `.github/workflows/build.yml` builds `QuickPaste.exe` and attaches it to the release.

## License

MIT
