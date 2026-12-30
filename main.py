#!/usr/bin/env python3
"""Pocket Notes: quick notes and a todo list for the CardputerZero.

Notes are saved to ~/notes.txt after every key. Todos live in ~/todos.json.
TAB switches between the Notes and Todo tabs.
"""
import json
import os

import cz

PATH = os.path.expanduser("~/notes.txt")
TODOS_PATH = os.path.expanduser("~/todos.json")
MAX_CHARS = 37  # characters that fit on one line at this font size
VISIBLE_ROWS = 5  # todo rows visible above the input row

BG = "#fbf7ee"
INK = "#2b2723"
MUTED = "#9a9184"
HINT = "#6f675c"
BAR = "#efe8da"
LINE = "#e2d9c8"
TITLE = "#3a3530"
INACTIVE = "#b0a89c"

note = {"text": "", "frame": 0}
mode = "notes"
todos = []
selected = 0
scroll = 0
draft = ""


def load_todos():
    """Read ~/todos.json, ignoring a missing or malformed file."""
    try:
        with open(TODOS_PATH) as f:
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


if cz.on_device():
    if os.path.exists(PATH):
        with open(PATH) as f:
            note["text"] = f.read()
    todos = load_todos()


def save():
    if not cz.on_device():  # previews on your computer leave your real notes alone
        return
    with open(PATH, "w") as f:
        f.write(note["text"])


def save_todos():
    if not cz.on_device():  # previews never touch the real todo list
        return
    tmp = TODOS_PATH + ".tmp"
    try:
        with open(tmp, "w") as f:
            json.dump(todos, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, TODOS_PATH)
    except OSError:
        pass


def ensure_visible():
    """Keep the selected todo inside the five-row window."""
    global scroll
    if not todos:
        scroll = 0
        return
    if selected < scroll:
        scroll = selected
    if selected >= scroll + VISIBLE_ROWS:
        scroll = selected - VISIBLE_ROWS + 1
    scroll = max(0, min(scroll, max(0, len(todos) - VISIBLE_ROWS)))


def add_todo():
    global draft, selected
    text = draft.strip()
    draft = ""
    if not text:
        return
    todos.append({"text": text, "done": False})
    selected = len(todos) - 1
    ensure_visible()
    save_todos()


def remove_selected():
    global selected
    if not todos:
        return
    del todos[selected]
    selected = max(0, min(selected, len(todos) - 1))
    ensure_visible()
    save_todos()


def toggle_selected():
    if not todos:
        return
    todos[selected]["done"] = not todos[selected]["done"]
    save_todos()


def note_key(key):
    if key == "BACKSPACE":
        note["text"] = note["text"][:-1]
    elif key == "ENTER":
        note["text"] += "\n"
    elif len(key) == 1:  # a typed character
        note["text"] += key
    else:
        return
    save()


def todo_key(key):
    global draft, selected
    if key == "ENTER":
        add_todo()
    elif key == "BACKSPACE":
        draft = draft[:-1]
    elif key == "DELETE":
        if draft:
            draft = draft[:-1]
        else:
            remove_selected()
    elif key == "UP":
        selected = max(0, selected - 1)
        ensure_visible()
    elif key == "DOWN":
        selected = min(max(0, len(todos) - 1), selected + 1)
        ensure_visible()
    elif key == " ":
        if draft:
            draft += " "
        else:
            toggle_selected()
    elif len(key) == 1:  # a typed character
        draft += key


def on_key(key):
    global mode
    if key == "TAB":
        mode = "todos" if mode == "notes" else "notes"
    elif mode == "notes":
        note_key(key)
    else:
        todo_key(key)
    return False


def update():
    note["frame"] += 1  # drives the blinking cursor


def wrapped_lines(text):
    lines = []
    for paragraph in text.split("\n"):
        while len(paragraph) > MAX_CHARS:
            cut = paragraph.rfind(" ", 0, MAX_CHARS + 1)
            cut = cut if cut > 0 else MAX_CHARS
            lines.append(paragraph[:cut])
            paragraph = paragraph[cut:].lstrip(" ")
        lines.append(paragraph)
    return lines


def truncate(screen, text, width):
    if screen.text_width(text, 13, False, True) <= width:
        return text
    while text and screen.text_width(text + "…", 13, False, True) > width:
        text = text[:-1]
    return text + "…"


def draw_tabs(screen, right_text):
    x = 10
    for name, key in (("Notes", "notes"), ("Todo", "todos")):
        active = key == mode
        screen.text(name, x=x, y=6, size=16, bold=active,
                    color=TITLE if active else INACTIVE)
        width = screen.text_width(name, 16, active)
        if active:
            screen.line(x, 25, x + width, 25, TITLE, 2)
        x += width + 14
    screen.text(right_text, x=10, y=8, size=12, color=MUTED, right=True)


def draw_notes(screen):
    draw_tabs(screen, "%d chars" % len(note["text"]))
    screen.line(10, 28, 310, 28, LINE)
    lines = wrapped_lines(note["text"])[-7:]  # the newest seven lines
    for i, line in enumerate(lines):
        cursor = "_" if i == len(lines) - 1 and note["frame"] % 2 == 0 else ""
        screen.text(line + cursor, x=10, y=34 + i * 16, size=13, mono=True, color=INK)
    screen.footer("Saved to ~/notes.txt · TAB todos · ESC quit",
                  color=HINT, background=BAR)


def draw_todos(screen):
    done = sum(1 for item in todos if item["done"])
    draw_tabs(screen, "%d/%d done" % (done, len(todos)))
    screen.line(10, 28, 310, 28, LINE)
    start = max(0, min(scroll, max(0, len(todos) - VISIBLE_ROWS)))
    for row, item in enumerate(todos[start:start + VISIBLE_ROWS]):
        index = start + row
        y = 34 + row * 16
        if index == selected:
            screen.rect(4, y - 2, 312, 16, color=BAR)
        prefix = "[x] " if item["done"] else "[ ] "
        color = MUTED if item["done"] else INK
        screen.text(truncate(screen, prefix + item["text"], 286),
                    x=10, y=y, size=13, mono=True, color=color)
    if not todos:
        screen.text("No todos yet", y=60, size=14, color=MUTED, center=True)
        screen.text("Type below and press ENTER", y=80, size=12,
                    color=INACTIVE, center=True)
    if start > 0:
        screen.text("▲", x=304, y=34, size=10, color=MUTED)
    if start + VISIBLE_ROWS < len(todos):
        screen.text("▼", x=304, y=100, size=10, color=MUTED)
    screen.rect(4, 116, 312, 22, color=BAR, radius=4)
    screen.text("New: ", x=10, y=120, size=13, mono=True, color=MUTED)
    x = 10 + screen.text_width("New: ", 13, False, True)
    cursor = "_" if note["frame"] % 2 == 0 else ""
    visible = draft + cursor
    while visible and screen.text_width(visible, 13, False, True) > 306 - x:
        visible = visible[1:]  # keep the end of a long draft in view
    screen.text(visible, x=x, y=120, size=13, mono=True, color=INK)
    screen.footer("ENTER add · SPACE done · DEL del · TAB notes",
                  color=HINT, background=BAR)


def draw(screen):
    screen.clear(BG)
    if mode == "notes":
        draw_notes(screen)
    else:
        draw_todos(screen)


if __name__ == "__main__":
    cz.run(draw, on_key, update, fps=2)
