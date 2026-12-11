"""Behaviour of the mascot on a fake desktop: every path ends back in rest."""
import random
import unittest

from tests.helpers import DESK, fake_desktop

import pet as pet_module
from pet import IDLE_ACTION, Pet

STEP = 1 / 30
KNOWN_MODES = {"idle", "preview", "listening", "doze", "asleep", "waking", "desk_intro", "desk_outro",
               "step", "roam", "turn", "return", "stomp", "rest", "fall", "land", "drag", "grab_pending",
               *pet_module.LEDGE_MODES, *pet_module.WORLD_MODES, *pet_module.AWAY_MODES}


class PetCase(unittest.TestCase):
    def setUp(self):
        random.seed(7)
        self.desk = fake_desktop(self)
        self.pet = Pet(desktop=False)
        self.pet.set_auto(False, self.pet.last)
        self.now = self.pet.last

    def run_until(self, done, seconds):
        """Advance simulated time until done() holds; return the seconds it took."""
        start = self.now
        while self.now - start < seconds:
            self.now += STEP
            self.pet.tick(self.now)
            self.assertIn(self.pet.mode, KNOWN_MODES)
            if done():
                return self.now - start
        self.fail(f"bleef hangen in {self.pet.mode} / {self.pet.action}")

    def idle(self):
        return self.pet.mode == "idle"


class PetTest(PetCase):

    def test_every_clip_plays_and_returns_to_rest(self):
        for name, entry in self.pet.library.catalog.items():
            if entry.get("cropped"):
                continue
            with self.subTest(clip=name):
                self.pet.preview(name, 1.0, now=self.now)
                expected = "trans_desk_sit" if name == "desk_work" else name
                if name.startswith("portal_"):  # a portal clip runs a short trip
                    expected = f"portal_{name.split('_')[1]}_out"
                self.assertEqual(self.pet.action, expected)
                self.run_until(self.idle, 25)

    def test_trip_through_every_portal(self):
        for kind in pet_module.PORTALS:
            with self.subTest(portal=kind):
                self.assertTrue(self.pet.leave(self.now, kind, seconds=20))
                self.run_until(lambda: self.pet.mode == "away", 6)
                self.run_until(lambda: self.pet.mode == "appear", 25)
                self.assertEqual(self.pet.action, f"portal_{kind}_in")
                self.run_until(self.idle, 6)
                self.assertTrue(DESK.left <= self.pet.x <= DESK.right)
                self.assertEqual(self.pet.y, DESK.bottom)

    def test_a_wish_calls_him_back(self):
        self.pet.leave(self.now, "rits", seconds=600)
        self.run_until(lambda: self.pet.mode == "away", 6)
        self.pet.preview("wave", 1.0, now=self.now)
        self.run_until(lambda: self.pet.mode == "appear", 3)
        self.run_until(lambda: self.pet.action == "wave", 6)
        self.run_until(self.idle, 6)
        self.pet.leave(self.now, "poef", seconds=600)
        self.run_until(lambda: self.pet.mode == "away", 6)
        self.pet.come_back()
        self.run_until(self.idle, 6)

    def test_drops_by_on_visits(self):
        self.pet.set_presence("Op bezoek", 10, 1, self.now)
        left = self.run_until(lambda: self.pet.mode == "vanish", 120)
        self.assertGreater(left, 55)
        self.run_until(lambda: self.pet.mode == "away", 6)
        away = self.run_until(lambda: self.pet.mode == "appear", 700)
        self.assertGreater(away, 590)
        self.run_until(self.idle, 6)
        self.pet.set_presence("Altijd", 10, 1, self.now)
        self.now += 120
        self.pet.tick(self.now)
        self.assertNotIn(self.pet.mode, pet_module.AWAY_MODES)

    def test_walk_stays_on_the_desktop(self):
        for _ in range(4):
            self.pet.roam(self.now)
            self.run_until(self.idle, 40)
            self.assertTrue(DESK.left <= self.pet.x <= DESK.right)
            self.assertEqual(self.pet.y, DESK.bottom)

    def test_fall_lands_on_the_floor(self):
        self.pet.y = 150
        self.pet.fall(self.now, 0)
        self.run_until(self.idle, 8)
        self.assertEqual(self.pet.y, DESK.bottom)

    def test_short_click_gives_a_reaction(self):
        self.desk["button"] = True
        self.pet.grab()
        self.assertEqual(self.pet.mode, "grab_pending")
        self.desk["button"] = False
        self.run_until(lambda: self.pet.mode == "preview", 1)
        self.assertIn(self.pet.action, self.pet.choices.groups["click"])
        self.run_until(self.idle, 10)

    def test_drag_and_drop(self):
        self.desk.update(button=True, mouse=(900, 900))
        self.pet.grab()
        self.desk["mouse"] = (700, 400)
        self.run_until(lambda: self.pet.mode == "drag", 1)
        for x in range(700, 600, -10):
            self.desk["mouse"] = (x, 400)
            self.now += STEP
            self.pet.tick(self.now)
        self.desk["button"] = False
        self.run_until(lambda: self.pet.mode == "fall", 1)
        self.run_until(self.idle, 8)
        self.assertEqual(self.pet.y, DESK.bottom)

    def test_shaken_off_walks_away_and_returns(self):
        self.pet.y = 300
        self.pet.fall(self.now, 0, shaken=True)
        self.run_until(lambda: self.pet.mode == "stomp", 8)
        self.run_until(lambda: self.pet.mode == "rest", 30)
        self.run_until(self.idle, 40)
        self.assertTrue(DESK.left <= self.pet.x <= DESK.right)

    def test_shaking_his_window_throws_him_off_with_a_feeling(self):
        from unittest import mock
        import windows as win
        box = [win.Rect(600, 500, 1400, 900)]
        feelings = []
        self.pet.on_feeling = lambda event, now: feelings.append(event)
        self.pet.platform = (42, box[0])
        self.pet.x, self.pet.y = 900, 500
        with mock.patch.object(win, "window_rect", lambda h: box[0]), \
                mock.patch.object(win, "visibility", lambda h: True), \
                mock.patch.object(win, "iconic", lambda h: False):
            offsets = iter([0, 40, -40, 40, -40, 40, -40] * 3)
            def shaken():
                dx = next(offsets, 0)
                box[0] = win.Rect(600+dx, 500, 1400+dx, 900)
                return self.pet.mode == "fall"
            self.run_until(shaken, 2)
            self.assertTrue(self.pet.shaken_off)
            self.run_until(lambda: self.pet.mode == "preview", 4)
            self.assertIn(self.pet.action, ("strong_anger", "angry", "frown"))
            self.assertEqual(feelings, ["geschud"])
            self.run_until(lambda: self.pet.mode == "stomp", 6)

    def test_reminder_sign(self):
        self.pet.attention("Vergadering om drie uur")
        self.assertEqual((self.pet.action, self.pet.message), ("sign_still", "Vergadering om drie uur"))
        self.run_until(self.idle, 20)
        self.assertEqual(self.pet.message, "")

    def test_sleep_and_wake(self):
        self.desk["idle"] = 600
        self.pet.enter("doze", self.now, "trans_doze_sleep", 3.2)
        self.run_until(lambda: self.pet.mode == "asleep", 10)
        self.desk["idle"] = 0
        self.run_until(lambda: self.pet.mode == "waking", 2)
        self.run_until(self.idle, 10)

    def test_preview_while_asleep_waits_for_waking(self):
        self.pet.enter("asleep", self.now, "sleep")
        self.desk["idle"] = 600
        self.pet.preview("wave", 1.0, now=self.now)
        self.assertEqual(self.pet.mode, "waking")
        self.run_until(lambda: self.pet.action == "wave", 10)
        self.run_until(self.idle, 10)

    def test_place_and_clean_up_a_folder(self):
        world = self.pet.world
        self.assertTrue(world.start_placing("folder", now=self.now))
        self.run_until(self.idle, 5)
        self.assertEqual(len(world.items), 1)
        self.assertTrue(world.start_cleanup(move=True, now=self.now))
        self.run_until(self.idle, 15)
        self.assertEqual(len(world.items), 1)
        self.assertTrue(world.start_cleanup(now=self.now))
        self.run_until(self.idle, 15)
        self.assertEqual(world.items, [])

    def test_unknown_clip_falls_back_to_rest_pose(self):
        self.pet.preview("bestaat_niet", 1.0, now=self.now)
        self.assertEqual(self.pet.action, IDLE_ACTION)
        self.run_until(self.idle, 5)

    def test_ten_minutes_on_his_own(self):
        """Spontaneous behaviour, music and absence for ten simulated minutes."""
        self.pet.set_auto(True, self.now)
        self.pet.pace = "Actief"
        self.pet.leave = lambda *args, **kwargs: False  # trips are tested on their own
        start = self.now
        modes = set()
        while self.now - start < 600:
            elapsed = self.now - start
            self.desk["idle"] = 0 if elapsed < 120 else elapsed - 120  # user leaves after two minutes
            playing = 60 <= elapsed < 110
            self.pet.observe_media("Muziek" if playing else "", "", .1 if playing else 0, .05 if playing else 0,
                                   self.now)
            self.now += STEP
            self.pet.tick(self.now)
            self.assertIn(self.pet.mode, KNOWN_MODES)
            modes.add(self.pet.mode)
        self.assertTrue({"idle", "listening"} <= modes, modes)
        self.assertTrue(modes & {"doze", "asleep"}, modes)


class SizeTest(PetCase):
    """Body distances follow the size setting; 100% behaves exactly as before."""

    def test_full_size_keeps_the_original_distances(self):
        self.pet.display_scale = 1.0
        self.assertEqual(self.pet.u(36), pet_module.px(36))
        self.assertEqual(self.pet.body(75), 75)
        self.assertIs(self.pet.world.px, pet_module.px)

    def test_small_size_stands_closer_to_the_screen_edge(self):
        for scale in (.75, 1.1):
            with self.subTest(scale=scale):
                self.pet.display_scale = scale
                self.pet.x = DESK.left
                self.pet.preview("wave", 1.0, now=self.now)
                self.assertAlmostEqual(self.pet.x, DESK.left + 75 * scale)
                self.run_until(self.idle, 10)

    def test_small_size_falls_and_walks_within_scaled_margins(self):
        self.pet.display_scale = .75
        self.pet.x, self.pet.y = DESK.right, 200
        self.pet.fall(self.now, 285)
        self.run_until(self.idle, 8)
        self.assertLessEqual(self.pet.x, DESK.right - 52 * .75)
        for _ in range(3):
            self.pet.roam(self.now)
            self.run_until(self.idle, 40)
            self.assertTrue(DESK.left + self.pet.u(36) - 1 <= self.pet.x <= DESK.right - self.pet.u(36) + 1)

    def cursor_at(self, dx):
        self.pet.display_scale = .75
        self.pet.set_auto(True, self.now)
        self.pet.next_idle = self.pet.idle_until = self.now + 999  # nothing else starts meanwhile
        self.desk["mouse"] = (round(self.pet.x + dx), round(self.pet.y - self.pet.u(88)))
        self.pet.world.react_after = 0

    def test_cursor_next_to_his_head_gets_a_bite(self):
        self.cursor_at(60)
        self.run_until(lambda: self.pet.action == "interact_bite_cursor", 4)

    def test_cursor_reach_shrinks_with_his_size(self):
        # 120 px away is out of reach at 75% (was within reach before scaling).
        self.cursor_at(120)
        for _ in range(int(4 / STEP)):
            self.now += STEP
            self.pet.tick(self.now)
            self.assertNotEqual(self.pet.action, "interact_bite_cursor")


if __name__ == "__main__":
    unittest.main()
