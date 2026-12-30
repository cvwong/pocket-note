# Pocket Notes

A tiny notepad and todo list for the M5Stack CardputerZero. Type on the
keyboard and your note is saved to `~/notes.txt` after every key, so it is
still there next time you open the app. `Enter` starts a new line, `Backspace`
deletes, `ESC` quits.

![Pocket Notes](screenshots/1.png)

## Tabs

Press `TAB` to switch between the **Notes** tab and the **Todo** tab.

| Tab | What it does |
|-----|--------------|
| **Notes** | Free-form note in `~/notes.txt`, saved after every key |
| **Todo** | Checklist in `~/todos.json`, saved on add, toggle and delete |

![Todo tab](screenshots/todo.png)

### Todo keys

| Key | Action |
|-----|--------|
| type | Start a new todo draft |
| `ENTER` | Add the draft to the list |
| `UP` / `DOWN` | Select a todo |
| `SPACE` | With an empty draft, toggle the selected todo done. Inside a draft, type a space |
| `DELETE` | Remove the selected todo when the draft is empty. Inside a draft, delete a character |
| `BACKSPACE` | Delete the last character of the draft |
| `TAB` | Switch back to Notes |

Todos are stored as `[{"text": "...", "done": false}]` in `~/todos.json`.
Five rows are visible at a time and scroll with the selection; done rows are
greyed out and the header shows `done/total`.

## Origin

This is a standalone copy of the source shipped in the CardputerZero app-store
package `pocket-notes` 1.0.0, published by **New-Kringster** on 2026-12-02
([catalog entry](https://github.com/CardputerZero/packages/tree/main/pool/main/pocket-notes),
[publish PR #1213](https://github.com/CardputerZero/packages/pull/1213)).
The package is MIT licensed (see [LICENSE](LICENSE)).

The original app only shipped as a `.deb`, with no public source repository.
`main.py` and the `cz.py` helper were extracted from
`pocket-notes_1.0.0_all.deb` (SHA-256 `12de41234fdb188dc6ea34eca24d66c5feb3f3998fccb9f983a97792a20e3b5c`);
they were unmodified in the initial commit. Version 1.1.0 adds the Todo tab to
`main.py`; `cz.py` is unchanged.

## Layout

| Path | Purpose |
|------|---------|
| `main.py` | The app: Notes and Todo tabs, keyboard handling, drawing, autosave |
| `cz.py` | Helper for the 320x170 framebuffer, keyboard input and desktop preview |
| `assets/pocket-notes.png` | App icon |
| `packaging/` | Launcher, `.desktop` entry and `.deb` build script |
| `screenshots/` | Store screenshots |

## Run on your computer (preview mode)

```sh
python3 -m pip install pillow
python3 main.py --preview
```

The preview renders to `preview.png` and never touches the real `~/notes.txt`
or `~/todos.json`. You can also feed keys:

```sh
python3 main.py --preview --keys "TAB,B,u,y,ENTER"
```

## Build the `.deb`

```sh
./packaging/build-deb.sh 1.1.0
# produces dist/pocket-notes_1.1.0_all.deb
```

Install it on a CardputerZero with `sudo dpkg -i dist/pocket-notes_1.1.0_all.deb`.

## Notes

- Runtime dependencies: `python3`, `python3-pil`.
- No network, camera, microphone or other hardware permissions.
- The store metadata categorises the app under "Creative & Office"; the
  original `.deb` control file said `Section: games`, which this repo changes
  to `utils`.
