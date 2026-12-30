#!/usr/bin/env python3
"""Notes: type a quick note on the keyboard. It saves itself after every key."""
import os

import cz

PATH = os.path.expanduser("~/notes.txt")
MAX_CHARS = 37  # characters that fit on one line at this font size
note = {"text": "", "frame": 0}

if cz.on_device() and os.path.exists(PATH):
    with open(PATH) as f:
        note["text"] = f.read()


def save():
    if not cz.on_device():  # previews on your computer leave your real notes alone
        return
    with open(PATH, "w") as f:
        f.write(note["text"])


def on_key(key):
    if key == "BACKSPACE":
        note["text"] = note["text"][:-1]
    elif key == "ENTER":
        note["text"] += "\n"
    elif len(key) == 1:  # a typed character
        note["text"] += key
    else:
        return False
    save()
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


def draw(screen):
    screen.clear("#fbf7ee")
    screen.text("Notes", x=10, y=6, size=16, bold=True, color="#3a3530")
    screen.text("%d chars" % len(note["text"]), x=10, y=8, size=12, color="#9a9184", right=True)
    screen.line(10, 28, 310, 28, "#e2d9c8")
    lines = wrapped_lines(note["text"])[-7:]  # the newest seven lines
    for i, line in enumerate(lines):
        cursor = "_" if i == len(lines) - 1 and note["frame"] % 2 == 0 else ""
        screen.text(line + cursor, x=10, y=34 + i * 16, size=13, mono=True, color="#2b2723")
    screen.footer("Saved to ~/notes.txt  ·  ESC to quit", color="#6f675c", background="#efe8da")


cz.run(draw, on_key, update, fps=2)
