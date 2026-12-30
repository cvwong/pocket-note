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


class SaveAsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.notes = os.path.join(self.tmp.name, "notes.txt")
        self.todos = os.path.join(self.tmp.name, "todos.json")
        self.config = os.path.join(self.tmp.name, "pocket-notes.json")
        self.app = main.App(self.notes, self.todos, self.config)

    def tearDown(self):
        self.tmp.cleanup()

    def type(self, text):
        for ch in text:
            self.app.handle_key("ENTER" if ch == "\n" else ch)

    def type_prompt(self, text):
        for ch in text:
            self.app.handle_key(ch)

    def read(self, path):
        with open(path) as f:
            return f.read()

    def test_expand_path(self):
        home = main.HOME_DIR
        self.assertEqual(main.expand_path("  "), "")
        self.assertEqual(main.expand_path("~/a.txt"), os.path.join(home, "a.txt"))
        self.assertEqual(main.expand_path("a.txt"), os.path.join(home, "a.txt"))
        self.assertEqual(main.expand_path("~/sub/a.txt"), os.path.join(home, "sub", "a.txt"))
        self.assertEqual(main.expand_path("/abs/deep.txt"), "/abs/deep.txt")
        self.assertEqual(main.expand_path("notes.txt\n"), os.path.join(home, "notes.txt"))

    def test_ctrl_o_opens_prompt_with_just_the_filename(self):
        self.type("Hi")
        self.app.handle_key("CTRL_O")
        self.assertEqual(self.app.prompt, "save")
        self.assertEqual(self.app.prompt_text, "notes.txt")

    def test_ctrl_o_is_ignored_on_the_todo_tab(self):
        self.app.handle_key("TAB")
        self.app.handle_key("CTRL_O")
        self.assertIsNone(self.app.prompt)
        self.assertEqual(self.app.draft, "")

    def test_escape_cancels_the_prompt_without_quitting(self):
        self.app.handle_key("CTRL_O")
        self.app.handle_key("x")
        self.assertIsNotNone(self.app.prompt)
        quit_now = self.app.handle_key("ESC")
        self.assertFalse(quit_now)          # ESC in the prompt is a cancel...
        self.assertIsNone(self.app.prompt)
        self.assertTrue(self.app.handle_key("ESC"))  # ...ESC outside still quits

    def test_save_as_writes_to_a_new_path_and_switches(self):
        target = os.path.join(self.tmp.name, "journal", "today.txt")
        self.type("Hello")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(target)
        self.app.handle_key("ENTER")
        self.assertEqual(self.read(target), "Hello")
        self.assertEqual(self.app.notes_path, target)
        self.assertIsNone(self.app.prompt)
        self.type("!")
        self.assertEqual(self.read(target), "Hello!")   # autosave follows the new file

    def test_chosen_path_is_remembered(self):
        target = os.path.join(self.tmp.name, "kept.txt")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(target)
        self.app.handle_key("ENTER")
        self.assertEqual(json.loads(self.read(self.config)), {"notes_path": target})
        self.assertEqual(main.App(None, self.todos, self.config).notes_path, target)

    def test_overwrite_needs_a_second_enter(self):
        other = os.path.join(self.tmp.name, "other.txt")
        with open(other, "w") as f:
            f.write("older text")
        self.type("new")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(other)
        self.app.handle_key("ENTER")
        self.assertEqual(self.read(other), "older text")  # first ENTER asks only
        self.assertIn("Overwrite", self.app.message)
        self.app.handle_key("ENTER")
        self.assertEqual(self.read(other), "new")
        self.assertEqual(self.app.notes_path, other)

    def test_saving_on_top_of_the_current_file_does_not_ask(self):
        target = self.notes
        self.type("same")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(target)
        self.app.handle_key("ENTER")
        self.assertEqual(self.read(target), "same")
        self.assertNotIn("Overwrite", self.app.message)

    def test_a_directory_is_refused_and_the_prompt_stays_open(self):
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(self.tmp.name)
        self.app.handle_key("ENTER")
        self.assertIn("directory", self.app.message)
        self.assertEqual(self.app.prompt, "save")
        self.assertEqual(self.app.notes_path, self.notes)

    def test_empty_name_is_refused(self):
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.app.handle_key("ENTER")
        self.assertIn("type a file name", self.app.message)
        self.assertEqual(self.app.prompt, "save")

    def test_unwritable_target_reports_an_error_and_keeps_the_prompt(self):
        target = os.path.join(self.tmp.name, "file-as-dir")
        with open(target, "w") as f:
            f.write("x")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(os.path.join(target, "inner.txt"))  # parent is a file
        self.app.handle_key("ENTER")
        self.assertIn("Save failed", self.app.message)
        self.assertEqual(self.app.prompt, "save")
        self.assertEqual(self.app.notes_path, self.notes)

    def test_bad_config_falls_back_to_the_default(self):
        with open(self.config, "w") as f:
            f.write("{not json")
        self.assertEqual(main.App(None, self.todos, self.config).notes_path, main.NOTES_PATH)
        with open(self.config, "w") as f:
            json.dump({"notes_path": 5}, f)          # wrong type
        self.assertEqual(main.App(None, self.todos, self.config).notes_path, main.NOTES_PATH)

    def test_editing_the_name_after_the_question_cancels_the_overwrite(self):
        other = os.path.join(self.tmp.name, "other.txt")
        with open(other, "w") as f:
            f.write("older text")
        self.type("new")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(other)
        self.app.handle_key("ENTER")
        self.assertIn("Overwrite", self.app.message)
        self.type("x")                     # target is no longer the same file
        self.assertEqual(self.app.message, "")
        self.app.handle_key("ENTER")
        self.assertEqual(self.read(other), "older text")   # not overwritten

    def test_confirm_does_not_carry_over_to_a_different_target(self):
        a = os.path.join(self.tmp.name, "a.txt")
        b = os.path.join(self.tmp.name, "b.txt")
        for path in (a, b):
            with open(path, "w") as f:
                f.write("old")
        self.app.handle_key("CTRL_O")
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(a)
        self.app.handle_key("ENTER")       # asks about a
        self.assertIn("Overwrite", self.app.message)
        for _ in range(len(self.app.prompt_text)):
            self.app.handle_key("BACKSPACE")
        self.type_prompt(b)
        self.app.handle_key("ENTER")       # must ask about b, not overwrite silently
        self.assertEqual(self.read(b), "old")
        self.assertIn("Overwrite", self.app.message)

    def test_normalize_key_maps_ctrl_o(self):
        self.assertEqual(main.normalize_key("\x0f"), "CTRL_O")
