"""cz.py: a tiny helper for CardputerZero apps.

It hides the fiddly parts (drawing to the 320x170 screen and reading the
keyboard) so an app only has to say what to draw and what to do on a key.

    import cz

    def on_key(key):      # "a", "A", "1", " ", "ENTER", "UP", "ESC", ...
        ...

    def draw(screen):     # called whenever the screen should be redrawn
        screen.clear("black")
        screen.text("Hello!", y=60, size=32, center=True)

    cz.run(draw, on_key)

On the device it draws to the real screen. Anywhere else (your Mac) it runs a
preview instead: `python3 myapp.py --preview` saves preview.png, and
`--keys "a,b,ENTER"` presses keys first so you can preview any state.
ESC quits unless on_key returns True to say it handled ESC itself.
"""

import argparse
import fcntl
import mmap
import os
import select
import signal
import struct
import sys
import time

from PIL import Image, ImageChops, ImageDraw, ImageFont

WIDTH, HEIGHT = 320, 170

_FONT_DIRS = [
    "/usr/share/fonts/truetype/dejavu",                          # the device and most Linux
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts"),  # copies for previews
]
_FONT_FILES = {
    (False, False): "DejaVuSans.ttf",
    (True, False): "DejaVuSans-Bold.ttf",
    (False, True): "DejaVuSansMono.ttf",
    (True, True): "DejaVuSansMono-Bold.ttf",
}
_font_cache = {}


def font(size=16, bold=False, mono=False):
    """A DejaVu font at `size` pixels, or Pillow's built-in font if missing."""
    key = (size, bold, mono)
    if key not in _font_cache:
        name = _FONT_FILES[(bold, mono)]
        for folder in _FONT_DIRS:
            path = os.path.join(folder, name)
            if os.path.exists(path):
                _font_cache[key] = ImageFont.truetype(path, size)
                break
        else:
            _font_cache[key] = ImageFont.load_default(size)
    return _font_cache[key]


class Screen:
    """A 320x170 canvas. Colours can be names ("red"), hex ("#ff8800") or (r, g, b)."""

    def __init__(self):
        self.width, self.height = WIDTH, HEIGHT
        self.image = Image.new("RGB", (WIDTH, HEIGHT), "black")
        self.draw = ImageDraw.Draw(self.image)  # full Pillow drawing, if you need more

    def clear(self, color="black"):
        self.draw.rectangle((0, 0, WIDTH, HEIGHT), fill=color)

    def text(self, text, x=0, y=0, size=16, color="white", bold=False, mono=False,
             center=False, right=False):
        """Draw text with its top-left at (x, y). center/right align it across the screen."""
        f = font(size, bold, mono)
        if center or right:
            w = self.text_width(text, size, bold, mono)
            x = (WIDTH - w) // 2 if center else WIDTH - w - x
        self.draw.text((x, y), text, font=f, fill=color)

    def text_width(self, text, size=16, bold=False, mono=False):
        return int(self.draw.textlength(text, font=font(size, bold, mono)))

    def rect(self, x, y, w, h, color="white", fill=True, radius=0, width=1):
        box = (x, y, x + w - 1, y + h - 1)
        if fill:
            self.draw.rounded_rectangle(box, radius=radius, fill=color)
        else:
            self.draw.rounded_rectangle(box, radius=radius, outline=color, width=width)

    def circle(self, cx, cy, r, color="white", fill=True, width=1):
        box = (cx - r, cy - r, cx + r, cy + r)
        if fill:
            self.draw.ellipse(box, fill=color)
        else:
            self.draw.ellipse(box, outline=color, width=width)

    def line(self, x1, y1, x2, y2, color="white", width=1):
        self.draw.line((x1, y1, x2, y2), fill=color, width=width)

    def footer(self, hint, color="#8a8f98", background="#16181d"):
        """A thin bar along the bottom that tells people which keys do what."""
        self.rect(0, HEIGHT - 20, WIDTH, 20, background)
        self.text(hint, y=HEIGHT - 17, size=12, color=color, center=True)


# ---------------------------------------------------------------- keyboard

_SHIFTED = {"1": "!", "2": "@", "3": "#", "4": "$", "5": "%", "6": "^", "7": "&",
            "8": "*", "9": "(", "0": ")", "-": "_", "=": "+", "[": "{", "]": "}",
            ";": ":", "'": '"', ",": "<", ".": ">", "/": "?", "\\": "|", "`": "~"}


# Linux key codes (from linux/input-event-codes.h) for the keys apps care about.
_LETTER_ROWS = {16: "qwertyuiop", 30: "asdfghjkl", 44: "zxcvbnm"}
_CHARS = {2 + i: c for i, c in enumerate("1234567890")}
for _first, _row in _LETTER_ROWS.items():
    _CHARS.update({_first + i: c for i, c in enumerate(_row)})
_CHARS.update({57: " ", 12: "-", 13: "=", 26: "[", 27: "]", 39: ";", 40: "'", 41: "`",
               43: "\\", 51: ",", 52: ".", 53: "/"})
_NAMED = {1: "ESC", 14: "BACKSPACE", 15: "TAB", 28: "ENTER", 96: "ENTER", 102: "HOME",
          103: "UP", 105: "LEFT", 106: "RIGHT", 107: "END", 108: "DOWN", 111: "DELETE"}
_NAMED.update({59 + n: "F%d" % (n + 1) for n in range(10)})
_SHIFT_KEYS, _CAPSLOCK, _EV_KEY = (42, 54), 58, 1
_EVENT = struct.Struct("llHHi")  # one input event: time, type, code, value


class _Keyboard:
    """Reads key presses from every keyboard the system knows about."""

    def __init__(self):
        self.shift = False
        self.capslock = False
        self.fds_ = []
        # /proc/bus/input/devices lists each input device; keyboards have a "kbd" handler.
        with open("/proc/bus/input/devices") as f:
            for block in f.read().split("\n\n"):
                handlers = [line for line in block.splitlines() if line.startswith("H:")]
                words = handlers[0].split() if handlers else []
                events = [w for w in words if w.startswith("event")]
                if "kbd" in words and events:
                    try:
                        self.fds_.append(os.open("/dev/input/" + events[0],
                                                 os.O_RDONLY | os.O_NONBLOCK))
                    except OSError:
                        pass

    def fds(self):
        return self.fds_

    def read(self, ready):
        """Turn raw key events into key names for the fds that select() said are ready."""
        keys = []
        for fd in ready:
            try:
                data = os.read(fd, _EVENT.size * 64)
            except (BlockingIOError, OSError):
                continue
            for _, _, kind, code, value in _EVENT.iter_unpack(data[:len(data) // _EVENT.size * _EVENT.size]):
                if kind != _EV_KEY:
                    continue
                if code in _SHIFT_KEYS:
                    self.shift = value != 0
                elif code == _CAPSLOCK and value == 1:
                    self.capslock = not self.capslock
                elif value in (1, 2):  # 1 = pressed, 2 = held down and repeating
                    key = self._name(code)
                    if key:
                        keys.append(key)
        return keys

    def _name(self, code):
        if code in _NAMED:
            return _NAMED[code]
        ch = _CHARS.get(code)
        if ch is None:
            return None
        if ch.isalpha():
            return ch.upper() if self.shift != self.capslock else ch
        return _SHIFTED.get(ch, ch) if self.shift else ch

    def close(self):
        for fd in self.fds_:
            os.close(fd)


# ---------------------------------------------------------------- framebuffer

def _to_rgb565(image):
    """Pack an RGB image into the screen's 16-bit little-endian colour format."""
    r, g, b = image.split()
    high = ImageChops.add(r.point(lambda v: v & 0xF8), g.point(lambda v: v >> 5))
    low = ImageChops.add(g.point(lambda v: (v << 3) & 0xE0), b.point(lambda v: v >> 3))
    return Image.merge("LA", (low, high)).tobytes()


class _Framebuffer:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDWR)
        var = bytearray(160)
        fcntl.ioctl(self.fd, 0x4600, var)  # FBIOGET_VSCREENINFO
        self.xres, self.yres, _, _, _, _, bpp = struct.unpack_from("7I", var)
        fix = bytearray(128)  # bigger than the kernel's struct, which it fills in
        fcntl.ioctl(self.fd, 0x4602, fix)  # FBIOGET_FSCREENINFO
        fields = struct.unpack_from("16sL4I3HI", fix)
        size, self.stride = fields[2], fields[9]
        if bpp != 16:
            raise RuntimeError("expected a 16-bit screen, found %d-bit" % bpp)
        self.mm = mmap.mmap(self.fd, size, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)

    def show(self, image):
        if image.size != (self.xres, self.yres):
            image = image.resize((self.xres, self.yres))
        data, row = _to_rgb565(image), self.xres * 2
        if self.stride == row:
            self.mm[:len(data)] = data
        else:
            for y in range(self.yres):
                self.mm[y * self.stride:y * self.stride + row] = data[y * row:(y + 1) * row]

    def close(self):
        self.mm.close()
        os.close(self.fd)


# ---------------------------------------------------------------- run loop

def _screen_device():
    # The CardputerZero's built-in screen is /dev/fb_lcd; /dev/fb0 is the HDMI output.
    for path in (os.environ.get("APPLAUNCH_LINUX_FBDEV_DEVICE"), "/dev/fb_lcd"):
        if path and os.path.exists(path):
            return path
    return None


def on_device():
    """True on a real CardputerZero, False when running a preview on your computer."""
    return "--preview" not in sys.argv and sys.platform.startswith("linux") and bool(_screen_device())


def run(draw, on_key=None, update=None, fps=10):
    """Run the app until ESC or until the launcher closes it.

    draw(screen)   paints the whole screen.
    on_key(key)    handles a key; return True to stop ESC from quitting.
    update()       optional, called `fps` times a second for animations and clocks.
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--preview", nargs="?", const="preview.png")
    parser.add_argument("--keys", default="")
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--scale", type=int, default=2)
    args, _ = parser.parse_known_args()

    if args.preview or not on_device():
        _preview(draw, on_key, update, args)
        return

    screen = Screen()
    fb = _Framebuffer(_screen_device())
    keyboard = _Keyboard()
    running = [True]

    def stop(*_):
        running[0] = False

    signal.signal(signal.SIGINT, stop)   # the launcher sends this on long-press ESC
    signal.signal(signal.SIGTERM, stop)

    frame_time = 1.0 / fps
    next_frame = time.monotonic()
    try:
        draw(screen)
        fb.show(screen.image)
        while running[0]:
            timeout = max(0.0, next_frame - time.monotonic())
            try:
                ready, _, _ = select.select(keyboard.fds(), [], [], timeout)
            except InterruptedError:
                continue
            dirty = False
            for key in keyboard.read(ready):
                handled = on_key(key) if on_key else False
                if key == "ESC" and not handled:
                    running[0] = False
                dirty = True
            if time.monotonic() >= next_frame:
                next_frame = time.monotonic() + frame_time
                if update:
                    update()
                dirty = dirty or update is not None
            if dirty and running[0]:
                draw(screen)
                fb.show(screen.image)
    finally:
        keyboard.close()
        fb.close()


def _preview(draw, on_key, update, args):
    """Off the device: press the --keys, run --frames updates, save a PNG."""
    for key in [k.strip() for k in args.keys.split(",") if k.strip()]:
        key = {"SPACE": " ", "COMMA": ","}.get(key, key)
        if on_key:
            on_key(key)
    for _ in range(args.frames):
        if update:
            update()
    screen = Screen()
    draw(screen)
    out = args.preview or "preview.png"
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    image = screen.image
    if args.scale > 1:
        image = image.resize((WIDTH * args.scale, HEIGHT * args.scale), Image.NEAREST)
    image.save(out)
    print("Not on a CardputerZero, so I saved a preview to %s" % out)
