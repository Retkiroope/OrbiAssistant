# Gemini's file tools (file_tools.py): project folders only, claim first, no secrets. Temp folders only.
import unittest
import _setup
import file_tools


class FileTools(unittest.TestCase):
    def setUp(self):
        self.root = _setup.temp_dir()
        (self.root / "App").mkdir()
        (self.root / "App" / "main.py").write_text("print('hi')\nx = 1\n", encoding="utf-8")
        (self.root / "Hack").mkdir()
        (self.root / "Hack" / "secret.py").write_text("no", encoding="utf-8")
        (self.root / ".env").write_text("KEY=1", encoding="utf-8")
        self.f = file_tools.Files([self.root])

    def test_list_and_search_skip_hack_and_env(self):
        listed = self.f.list_files()
        self.assertIn("main.py", listed)
        self.assertNotIn("secret.py", listed)
        self.assertNotIn(".env", listed)
        self.assertIn("main.py:2", self.f.search_files("x = 1"))
        self.assertEqual(self.f.search_files("no"), "No matches.")

    def test_read_has_line_numbers(self):
        self.assertIn("    2| x = 1", self.f.read_file(str(self.root / "App" / "main.py")))

    def test_outside_or_secret_is_refused(self):
        with self.assertRaises(ValueError):
            self.f.read_file(str(_setup.temp_dir() / "other.py"))
        with self.assertRaises(ValueError):
            self.f.read_file(str(self.root / ".env"))
        with self.assertRaises(ValueError):
            self.f.read_file(str(self.root / "Hack" / "secret.py"))
        with self.assertRaises(ValueError):
            self.f.read_file(str(self.root / "App" / ".." / ".." / "x.py"))

    def test_edit_needs_claim_and_exact_match(self):
        path = str(self.root / "App" / "main.py")
        with self.assertRaises(ValueError):
            self.f.edit_file(path, "x = 1", "x = 2")
        self.f.claimed.append((self.root.resolve(), "App"))
        self.assertIn("found 0 times", self.f.edit_file(path, "y = 1", "y = 2"))
        self.assertTrue(self.f.edit_file(path, "x = 1", "x = 2").startswith("Edited"))
        self.assertIn("x = 2", (self.root / "App" / "main.py").read_text(encoding="utf-8"))
        self.assertEqual(self.f.changed, [str((self.root / "App" / "main.py").resolve())])
        with self.assertRaises(ValueError):                      # other app not claimed
            self.f.write_file(str(self.root / "Other" / "a.py"), "1")
        self.assertTrue(self.f.write_file(str(self.root / "App" / "new.py"), "y = 3\n").startswith("Created"))


if __name__ == "__main__":
    unittest.main()
