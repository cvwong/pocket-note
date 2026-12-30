# Pocket Notes

A tiny notepad app for the M5Stack CardputerZero. Type on the keyboard and the
note is saved to `~/notes.txt` after every key, so it is still there next time
you open the app. `Enter` starts a new line, `Backspace` deletes, `ESC` quits.

![Pocket Notes](screenshots/1.png)

## Origin

This is a standalone copy of the source shipped in the CardputerZero app-store
package `pocket-notes` 1.0.0, published by **New-Kringster** on 2026-12-02
([catalog entry](https://github.com/CardputerZero/packages/tree/main/pool/main/pocket-notes),
[publish PR #1213](https://github.com/CardputerZero/packages/pull/1213)).
The package is MIT licensed (see [LICENSE](LICENSE)).

The original app only shipped as a `.deb`, with no public source repository.
`main.py` and the `cz.py` helper were extracted from
`pocket-notes_1.0.0_all.deb` (SHA-256 `12de41234fdb188dc6ea34eca24d66c5feb3f3998fccb9f983a97792a20e3b5c`)
and are unmodified in the initial commit.

## Layout

| Path | Purpose |
|------|---------|
| `main.py` | The app: keyboard handling, text buffer, drawing, autosave |
| `cz.py` | Helper for the 320x170 framebuffer, keyboard input and desktop preview |
| `assets/pocket-notes.png` | App icon |
| `packaging/` | Launcher, `.desktop` entry and `.deb` build script |
| `screenshots/` | Store screenshots |

## Run on your computer (preview mode)

```sh
python3 -m pip install pillow
python3 main.py --preview
```

The preview renders to `preview.png` and never touches the real `~/notes.txt`.
You can also feed keys:

```sh
python3 main.py --preview --keys "H,i,ENTER"
```

## Build the `.deb`

```sh
./packaging/build-deb.sh 1.0.0
# produces dist/pocket-notes_1.0.0_all.deb
```

Install it on a CardputerZero with `sudo dpkg -i dist/pocket-notes_1.0.0_all.deb`.

## Notes

- Runtime dependencies: `python3`, `python3-pil`.
- No network, camera, microphone or other hardware permissions.
- The store metadata categorises the app under "Creative & Office"; the
  original `.deb` control file said `Section: games`, which this repo changes
  to `utils`.
