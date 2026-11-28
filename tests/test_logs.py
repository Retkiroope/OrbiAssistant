# Chat history (chats.py), Orbi's own log (orbi_log.py), app locks (locks.py), notes -> ORBI_LOG.md (skills.py).
import json
import unittest
import _setup  # noqa: F401
import chats
import orbi_log
import locks


class Chats(unittest.TestCase):
    def setUp(self):
        self._file = chats.FILE
        chats.FILE = _setup.temp_dir() / "chats.json"

    def tearDown(self):
        chats.FILE = self._file

    def test_save_and_reopen(self):
        log = chats.ChatLog()
        log.add("user", "What is 2+2?")
        log.add("jarvis", "4.", "pro:default")
        log.add("note", "not saved")
        last = chats.recent(1)[0]
        self.assertEqual(last["title"], "What is 2+2?")
        self.assertEqual([m["role"] for m in last["msgs"]], ["user", "jarvis"])
        self.assertEqual(chats.memory(last["msgs"]),
                         [{"role": "user", "content": "What is 2+2?"}, {"role": "assistant", "content": "4."}])

    def test_memory_ends_with_an_answer(self):
        msgs = [{"role": "jarvis", "text": "hi"}, {"role": "user", "text": "a"}, {"role": "user", "text": "b"}]
        self.assertEqual(chats.memory(msgs), [])

    def test_most_recently_used_first(self):
        a, b = chats.ChatLog(), chats.ChatLog()
        a.add("user", "first")
        b.add("user", "second")
        a.add("user", "first again")
        self.assertEqual(chats.recent(1)[0]["title"], "first")


class OrbiLog(unittest.TestCase):
    def test_missing_file_created(self):
        d = _setup.temp_dir()
        orbi_log.sync_learned([d, d / "missing"], ["rule one"])
        text = (d / orbi_log.NAME).read_text(encoding="utf-8")
        self.assertIn("- rule one", text)
        self.assertIn(orbi_log.CHANGES, text)
        self.assertFalse((d / "missing").exists())

    def test_changes_newest_first_and_learned_rewritten(self):
        d = _setup.temp_dir()
        orbi_log.add_change(d, "### e1\nbody")
        orbi_log.add_change(d, "### e2\nbody")
        orbi_log.sync_learned([d], [])
        text = (d / orbi_log.NAME).read_text(encoding="utf-8")
        self.assertLess(text.index("### e2"), text.index("### e1"))
        self.assertIn("nothing saved yet", text)
        self.assertEqual(text.count(orbi_log.LEARNED), 1)

    def test_old_file_without_sections(self):
        d = _setup.temp_dir()
        (d / orbi_log.NAME).write_text("# old\nhello\n", encoding="utf-8")
        orbi_log.add_change(d, "### e\nx")
        orbi_log.sync_learned([d], ["x"])
        text = (d / orbi_log.NAME).read_text(encoding="utf-8")
        self.assertIn("hello", text)
        self.assertIn("### e", text)


class Locks(unittest.TestCase):
    def test_claim_holder_release(self):
        d = _setup.temp_dir()
        ok, other = locks.claim(d, "Toggler", "test", me="Claude (Claude app)")
        self.assertTrue(ok)
        self.assertEqual((locks.holder(d, "Toggler") or {}).get("by"), "Claude (Claude app)")   # seen by Orbi
        self.assertIsNone(locks.holder(d, "Multitool"))
        ok, other = locks.claim(d, "Toggler", "edit")          # Orbi is refused
        self.assertFalse(ok)
        self.assertEqual(other["by"], "Claude (Claude app)")
        locks.release(d, "Toggler", me="Claude (Claude app)")
        self.assertIsNone(locks.holder(d, "Toggler"))

    def test_lock_with_time_zone_is_kept(self):
        # Claude app writes "expires" with "+02:00"; Orbi used to see it as expired and drop it on release
        import datetime as dt, json
        d = _setup.temp_dir()
        exp = (dt.datetime.now().astimezone() + dt.timedelta(hours=3)).isoformat(timespec="seconds")
        (d / locks.FILE).write_text(json.dumps({"locks": [{"app": "jarvis", "by": "Claude (Claude app)", "task": "t",
                                                          "since": exp, "expires": exp}]}))
        self.assertEqual((locks.holder(d, "jarvis") or {}).get("by"), "Claude (Claude app)")
        locks.claim(d, "Multitool", "x")
        locks.release(d, "Multitool")
        self.assertEqual((locks.holder(d, "jarvis") or {}).get("by"), "Claude (Claude app)")

    def test_whole_folder_lock_covers_every_app(self):
        d = _setup.temp_dir()
        locks.claim(d, ".", "big change", me="Claude (Claude app)")
        self.assertIsNotNone(locks.holder(d, "Multitool/RobRun/ServerWaitEstimator"))

    def test_expired_lock_is_free(self):
        d = _setup.temp_dir()
        (d / "WORKING_NOW.json").write_text(json.dumps({"locks": [
            {"app": ".", "by": "Jarvis", "task": "x", "since": "2020-01-01T00:00:00+00:00",
             "expires": "2020-01-01T01:00:00+00:00"}]}), encoding="utf-8")
        self.assertIsNone(locks.holder(d, "Toggler"))

    def test_old_jarvis_lock_is_orbis_own(self):
        """28 Nov rename: a live lock Orbi wrote as "Jarvis" is still its own (not someone else's)."""
        d = _setup.temp_dir()
        (d / "WORKING_NOW.json").write_text(json.dumps({"locks": [
            {"app": "Toggler", "by": "Jarvis", "task": "x", "since": "2020-01-01T00:00:00+00:00",
             "expires": "2999-01-01T01:00:00+00:00"}]}), encoding="utf-8")
        self.assertIsNone(locks.holder(d, "Toggler"))
        ok, other = locks.claim(d, "Toggler", "edit")
        self.assertTrue(ok)
        self.assertEqual([l["by"] for l in locks.active(d)], ["Orbi"])       # the old lock is renewed as "Orbi"
        locks.release(d)
        self.assertEqual(locks.active(d), [])


class SkillsNotes(unittest.TestCase):
    def test_remember_and_forget_copy_notes_to_jarvis_log(self):
        try:
            import skills
        except Exception as e:      # PC-only packages missing (cloud)
            self.skipTest(f"skills.py can't load here: {e}")
        d = _setup.temp_dir()
        old = skills.MEMORY_FILE, dict(skills.CFG)
        try:
            skills.MEMORY_FILE = d / "memory.json"
            skills.CFG.clear()
            skills.CFG["project_folders"] = [str(d)]
            skills.remember("likes lime")
            skills.remember("short voice")
            skills.forget("lime")
            text = (d / orbi_log.NAME).read_text(encoding="utf-8")
            self.assertIn("- short voice", text)
            self.assertNotIn("lime", text)
        finally:
            skills.MEMORY_FILE = old[0]
            skills.CFG.clear()
            skills.CFG.update(old[1])


if __name__ == "__main__":
    unittest.main()
