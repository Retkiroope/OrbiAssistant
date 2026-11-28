# Word suggestions + learned word fixes (words.py). Run: python -m unittest discover -s tests (from jarvis)
import unittest
import _setup  # noqa: F401
import words

L = "en-US"


class WordsTest(unittest.TestCase):
    def setUp(self):
        self._file = words.FILE
        words.FILE = _setup.temp_dir() / "word_fixes.json"

    def tearDown(self):
        words.FILE = self._file

    def test_alternatives_per_word(self):
        alts = words.alternatives("open the jarbis settings", ["open the Jarvis settings", "open the service settings"])
        self.assertEqual(alts["jarbis"], ["Jarvis", "service"])

    def test_phrase_alternative_replaces_several_words(self):
        alts = words.alternatives("tell me about rob run", ["tell me about Robrun"])
        self.assertEqual(words.split_choice(alts["rob"][0]), ("Robrun", "rob run"))

    def test_same_fix_twice_becomes_automatic(self):
        words.learn("open jarbis now", "open Jarvis now", L)
        self.assertEqual(words.rules(L), [])
        words.learn("hey jarbis what time", "hey Jarvis what time", L)
        fixed, done = words.apply("Jarbis, open notepad. jarbis!", L)
        self.assertEqual(fixed, "Jarvis, open notepad. Jarvis!")
        self.assertEqual(done, [("jarbis", "Jarvis")])

    def test_putting_the_heard_word_back_forgets_the_fix(self):
        for _ in range(2):
            words.learn("hey jarbis", "hey Jarvis", L)
        words.learn("jarbis open", "jarbis open", L, auto=[("jarbis", "Jarvis")])
        self.assertNotIn("jarbis", words.fixes(L))

    def test_common_and_short_words_never_learned(self):
        for _ in range(3):
            words.learn("the cat is big", "a cat is big", L)
        self.assertNotIn("the", words.fixes(L))

    def test_rewrite_is_not_learned(self):
        words.learn("open notepad please", "what is the weather like in helsinki today", L)
        self.assertEqual(words.fixes(L), {})

    def test_short_phrase_fix(self):
        words.learn("play rob run", "play Robrun", L)
        words.learn("start rob run now", "start Robrun now", L)
        self.assertEqual(words.apply("open rob run", L)[0], "open Robrun")

    def test_languages_kept_apart(self):
        for _ in range(2):
            words.learn("hey jarbis", "hey Jarvis", L)
        self.assertEqual(words.fixes("fi-FI"), {})

    def test_suggestions_put_earlier_fixes_first(self):
        words.learn("open jarbis now", "open Jarvis now", L)
        self.assertEqual(words.suggestions("jarbis", L, {"jarbis": ["service"]}), ["Jarvis", "service"])

    def test_remove(self):
        for _ in range(2):
            words.learn("hey jarbis", "hey Jarvis", L)
        words.remove(L, "jarbis", "Jarvis")
        self.assertEqual(words.all_fixes(L), [])


if __name__ == "__main__":
    unittest.main()
