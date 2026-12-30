#!/usr/bin/env python3
"""Pocket Notes: a terminal notes and todo app.

Notes are saved to ~/notes.txt after every key; Ctrl+O opens Save As to write
them to any name and path, and that choice is remembered. Todos live in
~/todos.json. TAB switches between the Notes and Todo tabs, ESC quits.
"""
import curses
import json
import locale
import os
import sys

HOME_DIR = os.path.expanduser("~")
NOTES_PATH = os.path.join(HOME_DIR, "notes.txt")
TODOS_PATH = os.path.join(HOME_DIR, "todos.json")
CONFIG_PATH = os.path.join(HOME_DIR, ".config", "pocket-notes.json")
MIN_COLS = 36
MIN_ROWS = 8


def expand_path(raw):
    """Turn typed text into an absolute path: ~ expands, relative joins $HOME.

    Nothing is created and no directory is required to exist — only the parent
    directory has to be there when the file is actually written.
    """
    raw = raw.strip()
    if not raw:
        return ""
    raw = os.path.expanduser(raw)
    if not os.path.isabs(raw):
        raw = os.path.join(HOME_DIR, raw)
    return os.path.normpath(raw)


def read_config(path=CONFIG_PATH):
    """Last Save As choice, as a dict; anything malformed is ignored."""
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_config(notes_path, path=CONFIG_PATH):
    tmp = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w") as f:
            json.dump({"notes_path": notes_path}, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, path)
    except OSError:
        pass


class App:
    def __init__(self, notes_path=None, todos_path=None, config_path=None):
        self.config_path = config_path or CONFIG_PATH
        self.notes_path = notes_path or read_config(self.config_path).get("notes_path") or NOTES_PATH
        if not isinstance(self.notes_path, str):
            self.notes_path = NOTES_PATH
        self.todos_path = todos_path or TODOS_PATH
        self.notes = self._read_notes()
        self.todos = self._read_todos()
        self.mode = "notes"
        self.selected = 0
        self.scroll = 0
        self.draft = ""
        self.prompt = None      # "save" while the Save As prompt is open
        self.prompt_text = ""   # what has been typed into it
        self.message = ""       # one-shot status shown in the footer area
        self.message_style = ""
        self.confirm_target = ""  # the path the overwrite question is about

    # ------------------------------------------------------------ persistence

    def _read_notes(self):
        try:
            with open(self.notes_path) as f:
                return f.read()
        except (OSError, UnicodeError):
            return ""

    def _read_todos(self):
        """Read ~/todos.json, ignoring a missing or malformed file."""
        try:
            with open(self.todos_path) as f:
                raw = json.load(f)
        except (OSError, ValueError):
            return []
        if not isinstance(raw, list):
            return []
        items = []
        for entry in raw:
            if isinstance(entry, dict) and isinstance(entry.get("text"), str):
                items.append({"text": entry["text"], "done": bool(entry.get("done", False))})
        return items

    def save_notes(self):
        try:
            with open(self.notes_path, "w") as f:
                f.write(self.notes)
        except (OSError, UnicodeError):
            pass

    def save_todos(self):
        tmp = self.todos_path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(self.todos, f, indent=2, ensure_ascii=False)
                f.write("\n")
            os.replace(tmp, self.todos_path)
        except OSError:
            pass

    # ------------------------------------------------------------ state helpers

    def ensure_visible(self, visible_rows):
        """Keep the selected todo inside the visible part of the list."""
        if not self.todos:
            self.scroll = 0
            return
        if self.selected < self.scroll:
            self.scroll = self.selected
        if self.selected >= self.scroll + visible_rows:
            self.scroll = self.selected - visible_rows + 1
        self.scroll = max(0, min(self.scroll, max(0, len(self.todos) - visible_rows)))

    def add_todo(self):
        text = self.draft.strip()
        self.draft = ""
        if not text:
            return
        self.todos.append({"text": text, "done": False})
        self.selected = len(self.todos) - 1
        self.save_todos()

    def remove_selected(self):
        if not self.todos:
            return
        del self.todos[self.selected]
        self.selected = max(0, min(self.selected, len(self.todos) - 1))
        self.save_todos()

    def toggle_selected(self):
        if not self.todos:
            return
        self.todos[self.selected]["done"] = not self.todos[self.selected]["done"]
        self.save_todos()

    # ------------------------------------------------------------ save as

    def open_save_prompt(self):
        self.prompt = "save"
        # Seed with a bare filename rather than the whole current path: the
        # usual case is "same folder, new name", and the hint line shows the
        # folder a relative answer lands in.
        self.prompt_text = os.path.basename(self.notes_path)
        self.message = ""
        self.message_style = ""

    def save_prompt_key(self, key):
        if key == "ESC":
            self._close_prompt()
        elif key == "ENTER":
            self._commit_save()
        elif key == "BACKSPACE":
            if self.message_style == "confirm":
                self._clear_message()
            self.prompt_text = self.prompt_text[:-1]
        elif len(key) == 1 and key.isprintable():
            # Editing the name after an overwrite question answers it: the
            # question was about the old text, which is no longer the target.
            self._clear_message()
            self.prompt_text += key

    def _clear_message(self):
        self.message = ""
        self.message_style = ""
        self.confirm_target = ""

    def _close_prompt(self):
        self.prompt = None
        self.prompt_text = ""

    def _commit_save(self):
        target = expand_path(self.prompt_text)
        confirming = self.message_style == "confirm" and self.confirm_target == target
        if not target:
            return self._refuse("Save as: type a file name")
        if os.path.isdir(target):
            return self._refuse("Save as: that is a directory")
        if os.path.isfile(target) and not self._same_file(target, self.notes_path) and not confirming:
            # First ENTER on an existing file asks; ENTER again overwrites it.
            self.message = "Overwrite %s? ENTER yes · ESC no" % display_path(target)
            self.message_style = "confirm"
            self.confirm_target = target
            return
        self._write_to(target)

    def _refuse(self, text):
        self.message, self.message_style = text, "error"

    @staticmethod
    def _same_file(a, b):
        try:
            return os.path.realpath(a) == os.path.realpath(b)
        except OSError:
            return False

    def _write_to(self, target):
        try:
            parent = os.path.dirname(target)
            if parent and not os.path.isdir(parent):
                os.makedirs(parent, exist_ok=True)
            with open(target, "w") as f:
                f.write(self.notes)
        except (OSError, UnicodeError) as exc:
            self.message = "Save failed: %s" % (getattr(exc, "strerror", None) or exc)
            self.message_style = "error"
            return
        self.notes_path = target
        write_config(target, self.config_path)
        self._close_prompt()
        self.message, self.message_style = "Saved to %s" % display_path(target), "ok"

    # ------------------------------------------------------------ input

    def handle_key(self, key):
        """Handle one normalized key. Returns True to quit."""
        if self.prompt is not None:
            self.save_prompt_key(key)
            return False
        # A status line is a one-shot: any key clears it and then acts normally.
        # The exception is the overwrite question, which stays up so a key that
        # is meaningful in the prompt (Backspace, a character) can still edit it;
        # ESC below cancels it.
        if self.message:
            self._clear_message()
        if key == "ESC":
            return True
        if key == "CTRL_O":
            if self.mode == "notes":
                self.open_save_prompt()
            return False
        if key == "TAB":
            self.mode = "todos" if self.mode == "notes" else "notes"
            return False
        if self.mode == "notes":
            self.note_key(key)
        else:
            self.todo_key(key)
        return False

    def note_key(self, key):
        if key == "BACKSPACE":
            self.notes = self.notes[:-1]
        elif key == "ENTER":
            self.notes += "\n"
        elif len(key) == 1 and key.isprintable():
            self.notes += key
        else:
            return
        self.save_notes()

    def todo_key(self, key):
        if key == "ENTER":
            self.add_todo()
        elif key == "BACKSPACE":
            self.draft = self.draft[:-1]
        elif key == "DELETE":
            if self.draft:
                self.draft = self.draft[:-1]
            else:
                self.remove_selected()
        elif key == "UP":
            self.selected = max(0, self.selected - 1)
        elif key == "DOWN":
            self.selected = min(max(0, len(self.todos) - 1), self.selected + 1)
        elif key == " ":
            if self.draft:
                self.draft += " "
            else:
                self.toggle_selected()
        elif len(key) == 1 and key.isprintable():
            self.draft += key


# ---------------------------------------------------------------- drawing

def wrap_text(text, width):
    width = max(1, width)
    lines = []
    for paragraph in text.split("\n"):
        while len(paragraph) > width:
            cut = paragraph.rfind(" ", 0, width + 1)
            cut = cut if cut > 0 else width
            lines.append(paragraph[:cut])
            paragraph = paragraph[cut:].lstrip(" ")
        lines.append(paragraph)
    return lines


def put(stdscr, y, x, text, attr=0):
    """Write text without ever tripping over the screen edges."""
    rows, cols = stdscr.getmaxyx()
    if y < 0 or y >= rows or x >= cols:
        return
    limit = cols - 1 if y == rows - 1 else cols
    room = limit - x
    if room <= 0:
        return
    try:
        stdscr.addstr(y, x, text[:room], attr)
    except curses.error:
        pass


def put_line(stdscr, y, text, attr=0):
    """Write a padded line across the whole row."""
    rows, cols = stdscr.getmaxyx()
    if y < 0 or y >= rows:
        return
    limit = cols - 1 if y == rows - 1 else cols
    try:
        stdscr.addstr(y, 0, text[:limit].ljust(limit), attr)
    except curses.error:
        pass


def draw_header(stdscr, app, cols):
    x = 1
    for name, key in (("Notes", "notes"), ("Todo", "todos")):
        active = app.mode == key
        attr = (curses.A_BOLD | curses.A_UNDERLINE) if active else curses.A_DIM
        put(stdscr, 0, x, name, attr)
        x += len(name) + 2
    if app.mode == "notes":
        status = "%d chars" % len(app.notes)
    else:
        done = sum(1 for item in app.todos if item["done"])
        status = "%d/%d done" % (done, len(app.todos))
    sx = max(x, cols - 1 - len(status))
    put(stdscr, 0, sx, status, curses.A_DIM)
    put_line(stdscr, 1, "─" * cols)


def draw_footer(stdscr, full, short, cols, attr=curses.A_REVERSE):
    limit = cols - 1
    text = full if len(full) <= limit else short
    if len(text) > limit:
        text = text[:max(0, limit - 1)] + "…" if limit else ""
    pad = max(0, (limit - len(text)) // 2)
    put_line(stdscr, stdscr.getmaxyx()[0] - 1, " " * pad + text, attr)


def draw_notes(stdscr, app, rows, cols):
    width = max(1, cols - 2)
    lines = wrap_text(app.notes, width)
    visible = max(1, rows - 3)  # rows 2 .. rows-2, above the footer
    shown = lines[-visible:]
    for i, line in enumerate(shown):
        put(stdscr, 2 + i, 1, line)
    cursor_y = 2 + len(shown) - 1
    cursor_x = min(cols - 1, 1 + len(shown[-1]))
    if app.prompt == "save":
        return draw_save_prompt(stdscr, app, rows, cols)
    if app.message:
        style = curses.A_BOLD if app.message_style in ("error", "confirm") else curses.A_DIM
        draw_footer(stdscr, app.message, app.message, cols, style)
        return cursor_y, cursor_x
    draw_footer(stdscr, "Ctrl+O save as · TAB todos · ESC quit · " + display_path(app.notes_path),
                "Ctrl+O save · ESC quit", cols)
    return cursor_y, cursor_x


def display_path(path):
    home = HOME_DIR + os.sep
    return "~/" + path[len(home):] if path.startswith(home) else path


def draw_save_prompt(stdscr, app, rows, cols):
    y = rows - 2
    label = "Save as: "
    put(stdscr, y, 1, label, curses.A_DIM)
    avail = max(1, cols - 1 - (1 + len(label)))
    # Show the tail of a long path so the name being edited stays visible.
    text = app.prompt_text[-avail:]
    put(stdscr, y, 1 + len(label), text)
    target = expand_path(app.prompt_text)
    hint = ("→ " + display_path(target)) if target else "type a name; ~ and relative paths ok"
    if app.message:
        hint, style = app.message, curses.A_BOLD
    else:
        style = curses.A_DIM
    draw_footer(stdscr, hint, hint, cols, style)
    return y, min(cols - 1, 1 + len(label) + len(text))


def draw_todos(stdscr, app, rows, cols):
    visible = max(1, rows - 4)  # rows 2 .. rows-3, above the input row
    app.ensure_visible(visible)
    start = app.scroll
    if not app.todos:
        msg = "No todos yet — type below and press ENTER"
        if len(msg) > cols - 2:
            msg = "No todos yet"
        put(stdscr, 2 + max(0, (visible - 1) // 2), max(1, (cols - len(msg)) // 2),
            msg, curses.A_DIM)
    for row, item in enumerate(app.todos[start:start + visible]):
        index = start + row
        prefix = "[x] " if item["done"] else "[ ] "
        text = prefix + item["text"]
        max_w = cols - 2
        if len(text) > max_w:
            text = text[:max(0, max_w - 1)] + "…"
        y = 2 + row
        if index == app.selected:
            put_line(stdscr, y, " " + text, curses.A_REVERSE)
        else:
            put(stdscr, y, 1, text, curses.A_DIM if item["done"] else 0)
    if start > 0:
        put(stdscr, 2, cols - 2, "↑", curses.A_DIM)
    if start + visible < len(app.todos):
        put(stdscr, 2 + visible - 1, cols - 2, "↓", curses.A_DIM)
    y = rows - 2
    label = "New: "
    put(stdscr, y, 1, label, curses.A_DIM)
    avail = max(0, cols - 1 - (1 + len(label)))
    text = app.draft[-avail:] if avail else ""
    put(stdscr, y, 1 + len(label), text)
    cursor_x = min(cols - 1, 1 + len(label) + len(text))
    draw_footer(stdscr, "ENTER add · SPACE done · DEL del · TAB notes · ESC quit",
                "ENTER add · SPACE done · TAB notes", cols)
    return y, cursor_x


# ---------------------------------------------------------------- run loop

def normalize_key(key):
    if isinstance(key, int):
        return {
            curses.KEY_UP: "UP",
            curses.KEY_DOWN: "DOWN",
            curses.KEY_BACKSPACE: "BACKSPACE",
            curses.KEY_DC: "DELETE",
            curses.KEY_ENTER: "ENTER",
            curses.KEY_RESIZE: "RESIZE",
        }.get(key)
    if key == "\x1b":
        return "ESC"
    if key == "\t":
        return "TAB"
    if key in ("\n", "\r"):
        return "ENTER"
    if key in ("\x7f", "\b"):
        return "BACKSPACE"
    if key == "\x03":
        return "CTRL_C"
    if key == "\x0f":
        return "CTRL_O"
    return key


def run(stdscr, app):
    stdscr.keypad(True)
    try:
        curses.set_escdelay(25)
    except (AttributeError, curses.error):
        pass
    try:
        curses.curs_set(1)
    except curses.error:
        pass
    while True:
        rows, cols = stdscr.getmaxyx()
        stdscr.erase()
        if rows < MIN_ROWS or cols < MIN_COLS:
            msg = "Terminal too small — make it at least %dx%d" % (MIN_COLS, MIN_ROWS)
            if len(msg) > cols - 1:
                msg = "Terminal too small"
            put(stdscr, max(0, rows // 2), max(0, (cols - len(msg)) // 2), msg)
            try:
                curses.curs_set(0)
            except curses.error:
                pass
        else:
            try:
                curses.curs_set(1)
            except curses.error:
                pass
            draw_header(stdscr, app, cols)
            if app.mode == "notes":
                cy, cx = draw_notes(stdscr, app, rows, cols)
            else:
                cy, cx = draw_todos(stdscr, app, rows, cols)
            try:
                stdscr.move(cy, cx)
            except curses.error:
                pass
        stdscr.refresh()
        try:
            key = normalize_key(stdscr.get_wch())
        except curses.error:
            continue
        except KeyboardInterrupt:
            break
        if key is None or key == "RESIZE":
            continue
        if key == "CTRL_C":
            break
        if app.handle_key(key):
            break


def main():
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Pocket Notes is an interactive terminal app; run it from a terminal.",
              file=sys.stderr)
        return 1
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    app = App()
    try:
        curses.wrapper(run, app)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
