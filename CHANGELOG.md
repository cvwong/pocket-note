# Changelog

## 2.1.0 — 2026-12-30

- Added **Save As** (`Ctrl+O`, Notes tab): name the notes file and choose where
  it lives. A bare name or relative path lands in the home directory, `~` and
  absolute paths are accepted, and missing folders are created.
- Saving switches the app to the new file, so autosave follows it. Writing over
  an existing file asks for confirmation first.
- The chosen path is remembered in `~/.config/pocket-notes.json` and reopened on
  the next start; a missing or malformed config falls back to `~/notes.txt`.
- The Notes footer shows the current file instead of the fixed `~/.notes.txt`
  text.

## 2.0.0 — 2026-12-30

- Converted from the CardputerZero framebuffer UI to an interactive terminal
  (curses) UI that also works in a desktop terminal or over SSH.
- Removed `cz.py` and the Pillow dependency; only Python's standard library is
  needed now.
- Notes, todos, files and key bindings are unchanged: `TAB` switches tabs,
  `ESC` quits, notes save after every key, and `~/todos.json` is written
  atomically.
- The desktop entry now uses `Terminal=true`, and the `.deb` depends only on
  `python3`.
- Added a standard-library `unittest` suite for the notes/todo/key logic.
- The last framebuffer version is commit `b0acd23`.

## 1.1.0 — 2026-12-30

- Added the **Todo** tab: browse, add, complete and delete todos.
- Todos are stored in `~/todos.json`; notes remain in `~/notes.txt`.
- `TAB` switches between the Notes and Todo tabs.
- `main.py` is now safe to import (entry point guarded) for testing.

## 1.0.0 — 2026-12-02

- Initial import of the app source extracted from `pocket-notes_1.0.0_all.deb`
  (published by New-Kringster in the CardputerZero app store).
