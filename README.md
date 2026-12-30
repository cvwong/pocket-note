# Pocket Notes

A terminal notes and todo app for the M5Stack CardputerZero, a Linux desktop,
or any terminal you reach over SSH. Notes autosave to `~/notes.txt` — or to any
file you pick with **Save As** — and todos live in `~/todos.json`.

![Pocket Notes — Notes tab](screenshots/notes.png)

## Requirements

- Python 3.8+ with the standard-library `curses` module (present on Linux and
  macOS; on Windows install `windows-curses` first).
- A UTF-8 terminal at least 36x8.
- No third-party Python packages.

## Run

```sh
python3 main.py
```

`ESC` or `Ctrl+C` quits.

## Tests

```sh
python3 -m unittest discover -s tests
```

## Tabs

Press `TAB` to switch between **Notes** and **Todo**. The active tab is bold
and underlined; the header shows the character count on the Notes tab and
`done/total` on the Todo tab.

### Notes

Everything typed is appended to `~/notes.txt` and saved after every key.
`ENTER` adds a newline and `BACKSPACE` deletes the last character. Lines wrap
to the terminal width and the newest lines stay in view.

#### Save As

| Key | Action |
|-----|--------|
| `Ctrl+O` | Open the Save As prompt (Notes tab only) |

The prompt opens pre-filled with the current file name (for example
`notes.txt`); `BACKSPACE` edits it and `ENTER` saves, `ESC` cancels without
quitting. The name may be:

- a bare name — `journal.txt` — which lands in your home directory;
- a relative path — `notes/2026/today.txt` — also under your home directory;
- `~` or an absolute path — `~/work/today.txt`, `/mnt/usb/today.txt`;
- any of these with a folder that does not exist yet; it is created.

The footer shows the resulting path as you type. Saving switches the app to the
new file, so further edits autosave there. Writing over an existing file asks
`Overwrite …? ENTER yes · ESC no` first. The chosen file is remembered in
`~/.config/pocket-notes.json` and reopened on the next start; delete that file
to go back to `~/notes.txt`.

### Todo

![Pocket Notes — Todo tab](screenshots/todo.png)

| Key | Action |
|-----|--------|
| type | Start a new todo draft |
| `ENTER` | Add the draft to the list |
| `UP` / `DOWN` | Select a todo |
| `SPACE` | With an empty draft, toggle the selected todo done. Inside a draft, type a space |
| `DELETE` | Remove the selected todo when the draft is empty. Inside a draft, delete a character |
| `BACKSPACE` | Delete the last character of the draft |
| `TAB` | Switch back to Notes |

Todos are stored as `[{"text": "...", "done": false}]` in `~/todos.json`. The
list scrolls with the selection and shows `↑`/`↓` when there is more above or
below; done rows are dimmed.

## Origin

This started as a standalone copy of the source shipped in the CardputerZero
app-store package `pocket-notes` 1.0.0, published by **New-Kringster** on
2026-12-02 ([catalog entry](https://github.com/CardputerZero/packages/tree/main/pool/main/pocket-notes),
[publish PR #1213](https://github.com/CardputerZero/packages/pull/1213)).
The package is MIT licensed (see [LICENSE](LICENSE)).

- `main.py` and the `cz.py` helper were extracted from
  `pocket-notes_1.0.0_all.deb` (SHA-256 `12de41234fdb188dc6ea34eca24d66c5feb3f3998fccb9f983a97792a20e3b5c`).
- 1.1.0 added the Todo tab.
- 2.0.0 replaced the CardputerZero framebuffer UI with this interactive
  terminal UI; `cz.py` and the Pillow dependency were removed.
- 2.1.0 added Save As (`Ctrl+O`): write notes to any name and path, with the
  choice remembered in `~/.config/pocket-notes.json`.
- The last framebuffer version is commit `b0acd23`.

## Layout

| Path | Purpose |
|------|---------|
| `main.py` | The whole app: data, keys and curses drawing |
| `tests/` | Unit tests for notes, todos, wrapping and key handling |
| `screenshots/` | README screenshots of the Notes and Todo tabs |
| `assets/pocket-notes.png` | App icon for the desktop entry |
| `packaging/` | Launcher, `.desktop` entry (`Terminal=true`) and `.deb` build script |

## Build the `.deb`

```sh
./packaging/build-deb.sh 2.0.0
# produces dist/pocket-notes_2.0.0_all.deb
```

The package installs `main.py` under `/usr/share/APPLaunch/apps/pocket-notes`
and a desktop entry that launches it in a terminal (`Terminal=true`). Install
with `sudo dpkg -i dist/pocket-notes_2.0.0_all.deb`. It depends only on
`python3`.

## Notes

- No network, camera, microphone or other hardware permissions.
- The Todo list now uses all the rows the terminal gives it instead of the
  fixed five rows of the framebuffer version.
