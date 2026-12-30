import curses
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main


class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.notes = os.path.join(self.tmp.name, "notes.txt")
        self.todos = os.path.join(self.tmp.name, "todos.json")
        self.app = main.App(self.notes, self.todos)

    def tearDown(self):
        self.tmp.cleanup()

    def type(self, text):
        for ch in text:
            self.app.handle_key("ENTER" if ch == "\n" else ch)

    def read(self, path):
        with open(path) as f:
            return f.read()

    def test_notes_save_after_every_key(self):
        self.type("Hi")
        self.assertEqual(self.read(self.notes), "Hi")
        self.app.handle_key("ENTER")
        self.type("there")
        self.assertEqual(self.read(self.notes), "Hi\nthere")
        self.app.handle_key("BACKSPACE")
        self.assertEqual(self.read(self.notes), "Hi\nther")

    def test_escape_quits(self):
        self.assertTrue(self.app.handle_key("ESC"))
        self.assertFalse(self.app.handle_key("a"))

    def test_tab_switches_tabs(self):
        self.app.handle_key("TAB")
        self.assertEqual(self.app.mode, "todos")
        self.app.handle_key("TAB")
        self.assertEqual(self.app.mode, "notes")

    def test_todo_add_toggle_delete(self):
        self.app.handle_key("TAB")
        self.type("Buy milk")
        self.app.handle_key("ENTER")
        self.type("Call mom")
        self.app.handle_key("ENTER")
        self.assertEqual([t["text"] for t in self.app.todos],
                         ["Buy milk", "Call mom"])
        self.app.handle_key("UP")
        self.app.handle_key(" ")  # empty draft toggles the selected todo
        self.assertTrue(self.app.todos[0]["done"])
        self.assertEqual(json.loads(self.read(self.todos)),
                         [{"text": "Buy milk", "done": True},
                          {"text": "Call mom", "done": False}])
        self.app.handle_key("DOWN")
        self.app.handle_key("DELETE")
        self.assertEqual([t["text"] for t in self.app.todos], ["Buy milk"])

    def test_draft_editing(self):
        self.app.handle_key("TAB")
        self.type("abc")
        self.app.handle_key("BACKSPACE")
        self.assertEqual(self.app.draft, "ab")
        self.app.handle_key("DELETE")
        self.assertEqual(self.app.draft, "a")
        self.app.handle_key("DELETE")
        self.assertEqual(self.app.todos, [])  # DELETE edited the draft, not the list
        self.assertEqual(self.app.draft, "")

    def test_malformed_todo_files_are_ignored(self):
        for content in ("{not json", '{"oops": true}'):
            with open(self.todos, "w") as f:
                f.write(content)
            self.assertEqual(main.App(self.notes, self.todos).todos, [])

    def test_load_accepts_good_entries_only(self):
        with open(self.todos, "w") as f:
            json.dump([{"text": "A"}, {"text": 5}, "x",
                       {"text": "B", "done": 1}], f)
        self.assertEqual(main.App(self.notes, self.todos).todos,
                         [{"text": "A", "done": False}, {"text": "B", "done": True}])

    def test_keeps_selection_visible(self):
        self.app.handle_key("TAB")
        for i in range(12):
            self.app.draft = "item %d" % i
            self.app.add_todo()
        self.app.ensure_visible(5)
        self.assertEqual((self.app.selected, self.app.scroll), (11, 7))
        self.app.selected = 0
        self.app.ensure_visible(5)
        self.assertEqual(self.app.scroll, 0)

    def test_wrap_text(self):
        self.assertEqual(main.wrap_text("hello world", 5), ["hello", "world"])
        self.assertEqual(main.wrap_text("a\nb", 10), ["a", "b"])
        self.assertEqual(main.wrap_text("", 10), [""])

    def test_normalize_key(self):
        self.assertEqual(main.normalize_key("\t"), "TAB")
        self.assertEqual(main.normalize_key("\n"), "ENTER")
        self.assertEqual(main.normalize_key("\x1b"), "ESC")
        self.assertEqual(main.normalize_key(curses.KEY_UP), "UP")
        self.assertEqual(main.normalize_key(curses.KEY_DC), "DELETE")
        self.assertEqual(main.normalize_key("a"), "a")


if __name__ == "__main__":
    unittest.main()
