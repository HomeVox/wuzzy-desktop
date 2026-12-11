"""Only Wuzzy: start with broken settings, everything on, recover from errors, close cleanly."""
import gc
import json
import logging
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

import plans
import wuzzy
from pet import IDLE_ACTION

BROKEN = {"auto": "ja", "long_after": "abc", "pace": 5, "visible": False, "build": False,
          "reminders": [{"label": "x"}, {"when": time.time() + 3600, "label": "later"}]}


class AppTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(gc.collect)
        self.addCleanup(lambda: setattr(self, "app", None))
        # These tests run on the real desktop: he must never move a real window here.
        guard = mock.patch.object(plans.Planner, "movable", lambda planner, now: [])
        guard.start()
        self.addCleanup(guard.stop)
        folder = Path(tempfile.mkdtemp())
        self.data = folder / "settings.json"
        self.data.write_text(json.dumps(BROKEN), encoding="utf-8")
        for name, value in {"DATA": self.data, "LOG": folder / "activity.log"}.items():
            patcher = mock.patch.object(wuzzy, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        logger = logging.getLogger("wuzzy")
        handler = logging.FileHandler(folder / "test.log", encoding="utf-8")
        logger.addHandler(handler)
        self.addCleanup(lambda: (logger.removeHandler(handler), handler.close()))
        self.root = tk.Tk()
        self.addCleanup(lambda: setattr(self, "root", None))
        self.app = wuzzy.App(self.root)
        self.addCleanup(self.app.quit)
        self.pump(10)

    def pump(self, times):
        for _ in range(times):
            self.root.update()
            time.sleep(.02)

    def test_only_wuzzy_and_everything_on(self):
        app = self.app
        self.assertEqual(self.root.state(), "withdrawn", "no control window")
        self.assertTrue(app.pet.visible and app.pet.auto)
        self.assertTrue(app.planner.enabled and app.planner.build)
        self.assertEqual(app.pet.display_scale, .75)
        self.assertEqual(app.pet.pace, "Standaard")
        self.assertEqual([r["label"] for r in app.reminders], ["later"])
        self.assertIsNotNone(app.tray, "an icon by the clock to close him")
        self.assertTrue(app.tray.shown)

    def test_recovers_when_tick_and_idle_both_fail(self):
        pet = self.app.pet
        pet.mode, pet.action = "preview", "wave"
        failing = mock.Mock(side_effect=RuntimeError("testfout"))
        with mock.patch.object(pet, "tick", failing), mock.patch.object(pet, "enter", failing):
            self.app.tick()
        self.assertEqual((pet.mode, pet.action), ("idle", IDLE_ACTION))
        self.assertIsNone(pet.transition)
        self.pump(10)  # the loop keeps running

    def test_tray_quit_closes_everything_and_saves(self):
        with mock.patch.object(self.app.media, "close", side_effect=RuntimeError("testfout")):
            self.app.tray.on_quit()
            self.pump(3)
        with self.assertRaises(tk.TclError):
            self.root.winfo_exists()
        self.assertIsNone(self.app.tray.hwnd)
        saved = json.loads(self.data.read_text(encoding="utf-8"))
        self.assertEqual([r["label"] for r in saved["reminders"]], ["later"])
        self.assertTrue(self.data.with_name("mind.json").exists())

    def test_a_due_reminder_shows_his_sign(self):
        app = self.app
        app.reminders.insert(0, {"when": time.time() - 1, "label": "Thee zetten"})
        now = time.monotonic()
        for _ in range(600):
            time.sleep(.005)
            now += 1 / 30
            app.update_frame(now)
            if app.pet.message == "Thee zetten":
                break
        self.assertEqual(app.pet.message, "Thee zetten")
        self.assertEqual([r["label"] for r in app.reminders], ["later"])

    def test_a_notification_calls_him_back_with_a_sign(self):
        app = self.app
        app.planner.enabled = False          # no plan of his own in between
        app.pet.enter("idle", time.monotonic())
        self.assertTrue(app.pet.leave(kind="poef", seconds=600))
        now = time.monotonic()
        for _ in range(400):
            time.sleep(.01)  # clips load in a background thread
            now += 1 / 30
            app.pet.tick(now)
            if app.pet.mode == "away":
                break
        self.assertEqual(app.pet.mode, "away")
        notes = [[{"app": "Outlook", "text": "Geheim"}], []]
        app.notes = mock.Mock(poll=lambda _now: notes.pop(0) if notes else [])
        app.next_note = 0
        app.update_frame(now)
        for _ in range(600):
            time.sleep(.01)
            now += 1 / 30
            app.pet.tick(now)
            if app.pet.action == "sign_still":
                break
        self.assertEqual(app.pet.action, "sign_still")
        self.assertEqual(app.pet.message, "Melding van Outlook")
        self.assertEqual(app.note_text([{"app": "A", "text": "x"}, {"app": "B", "text": ""}, {"app": "A", "text": ""}]),
                         "3 meldingen: A, B")

    def test_right_click_on_him_opens_nothing(self):
        import inspect
        import windows
        self.assertNotIn("on_context", inspect.signature(windows.Overlay).parameters)


if __name__ == "__main__":
    unittest.main()
