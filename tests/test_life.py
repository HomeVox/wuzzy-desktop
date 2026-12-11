"""His own life: needs, moods, plans and the world of windows he builds with."""
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import DESK, fake_desktop

import pet as pet_module
import plans as plans_module
import windows as win
from mind import MOODS, PLANS, Mind
from pet import Pet
from plans import Planner

STEP = 1 / 20
KNOWN_MODES = {"idle", "preview", "listening", "doze", "asleep", "waking", "desk_intro", "desk_outro",
               "step", "roam", "turn", "return", "stomp", "rest", "fall", "land", "drag", "grab_pending",
               *pet_module.LEDGE_MODES, *pet_module.WORLD_MODES, *pet_module.AWAY_MODES}


class MindTest(unittest.TestCase):
    def setUp(self):
        self.mind = Mind(rng=random.Random(3))

    def test_every_mood_clip_exists(self):
        catalog = Pet(desktop=False).library.catalog
        for name, (_, clips) in MOODS.items():
            for clip in clips:
                self.assertIn(clip, catalog, name)
        for clip in plans_module.HOBBIES + plans_module.LOOK + ("tend_plant", "carry_box", "fall_glide",
                                                                  "pose_cheer", "delight", "satisfied", "yawn"):
            self.assertIn(clip, catalog)

    def test_moods_linger_then_fade_to_the_baseline(self):
        self.mind.feel("geschud")
        self.assertEqual(self.mind.mood, "knorrig")
        self.mind.update(20*60)
        self.assertEqual(self.mind.mood, "knorrig", "a shake still bothers him after 20 minutes")
        for _ in range(12):
            self.mind.update(15*60)
        self.assertNotEqual(self.mind.mood, "knorrig")

    def test_loss_saddens_a_cheerful_one_and_angers_a_grumpy_one(self):
        self.mind.mood, self.mind.strength = "blij", .5
        self.assertEqual(self.mind.feel("bouwwerk_weg"), "verdrietig")
        self.mind.mood, self.mind.strength = "knorrig", .5
        self.assertEqual(self.mind.feel("bouwwerk_weg"), "knorrig")

    def test_needs_drift(self):
        start = dict(self.mind.needs)
        self.mind.update(60*60, activity="rust")
        self.assertLess(self.mind.needs["energie"], start["energie"])
        self.assertGreater(self.mind.needs["verveling"], start["verveling"])
        tired = self.mind.needs["energie"]
        self.mind.update(30*60, activity="slaap")
        self.assertGreater(self.mind.needs["energie"], tired)

    def test_plans_follow_his_state(self):
        facts = {"vensters": 3, "bouwen": True, "hoog_venster": True, "kamer_mist": True, "kamer": False}
        self.mind.needs.update(energie=.05)
        self.mind.mood = "slaperig"
        sleepy = [self.mind.choose_plan(facts) for _ in range(200)]
        self.assertGreater(sleepy.count("dutje"), 50)
        self.mind.needs.update(energie=.9, verveling=.8)
        self.mind.mood = "ondernemend"
        busy = [self.mind.choose_plan(facts) for _ in range(200)]
        self.assertGreater(busy.count("trap"), 30)
        self.assertTrue(set(busy) <= set(PLANS))
        no_build = [self.mind.choose_plan(dict(facts, bouwen=False)) for _ in range(200)]
        self.assertNotIn("trap", no_build)
        self.assertNotIn("ruimte", no_build)

    def test_memory_survives_a_restart_and_he_slept_meanwhile(self):
        path = Path(tempfile.mkdtemp()) / "mind.json"
        first = Mind(path)
        first.needs.update(energie=.1)
        first.room = ["kussen"]
        first.home = .2
        first.save()
        data = json.loads(path.read_text(encoding="utf-8"))
        data["saved"] -= 3*3600
        path.write_text(json.dumps(data), encoding="utf-8")
        second = Mind(path)
        self.assertTrue(second.load())
        self.assertEqual(second.room, ["kussen"])
        self.assertEqual(second.home, .2)
        self.assertGreater(second.needs["energie"], .9)

    def test_broken_memory_is_ignored(self):
        path = Path(tempfile.mkdtemp()) / "mind.json"
        path.write_text("{kapot", encoding="utf-8")
        self.assertFalse(Mind(path).load())

    def test_weather_colours_his_day(self):
        self.mind.set_weather("zon", 22)
        self.assertEqual(self.mind.mood, "ondernemend")
        self.assertEqual(self.mind.weather[:2], ("zon", 22))


class World:
    """A fake desktop with real-looking windows he may move."""
    def __init__(self, test):
        self.windows = {
            101: win.Rect(100, 120, 900, 700),     # the user's editor: in front, being typed in
            102: win.Rect(1000, 200, 1700, 760),
            103: win.Rect(300, 400, 1100, 900),
            104: win.Rect(1200, 500, 1800, 950),
        }
        self.foreground = 101
        self.moves = []
        stack = []
        for name, value in {
            "window_platforms": lambda: list(self.windows.items()),
            "target_window": lambda previous=None: self.foreground,
            "foreground": lambda: self.foreground,
            "window_rect": lambda h: self.windows.get(h),
            "valid": lambda h: h in self.windows,
            "visibility": lambda h: h in self.windows,
            "iconic": lambda h: False,
            "zoomed": lambda h: False,
            "window_style": lambda h: True,
            "window_title": lambda h: "Venster",
            "window_application": lambda h: "app.exe",
            "close_position": lambda h, rect: (rect.right - 20, rect.top + 15, True),
            "move_window": self.move,
        }.items():
            patcher = mock.patch.object(win, name, value)
            patcher.start()
            stack.append(patcher)
        test.addCleanup(lambda: [p.stop() for p in stack])

    def move(self, h, left, top, width=None, height=None):
        if h not in self.windows:
            return False
        old = self.windows[h]
        width = old.width if width is None else width
        height = old.height if height is None else height
        self.windows[h] = win.Rect(round(left), round(top), round(left + width), round(top + height))
        self.moves.append(h)
        return True


class LifeTest(unittest.TestCase):
    def setUp(self):
        random.seed(5)
        self.desk = fake_desktop(self, idle=0.0)
        self.world = World(self)
        self.folder = Path(tempfile.mkdtemp())
        self.pet = Pet(desktop=False)
        self.pet.set_auto(True, self.pet.last)
        self.mind = Mind(self.folder / "mind.json", rng=random.Random(5))
        self.planner = Planner(self.pet, self.mind, desktop=False)
        self.now = self.pet.last

    def live(self, seconds, *, user_idle=None, check=None):
        modes, plans = set(), set()
        start = self.now
        while self.now - start < seconds:
            self.now += STEP
            if user_idle is not None:
                self.desk["idle"] = user_idle(self.now - start)
            self.pet.tick(self.now)
            self.assertIn(self.pet.mode, KNOWN_MODES)
            modes.add(self.pet.mode)
            plans.add(self.planner.plan)
            if check:
                check()
        return modes, plans

    def test_two_hours_of_his_own_life(self):
        """He picks varied plans, finishes them and never touches the window being typed in."""
        def never_the_editor():
            self.assertNotIn(101, self.world.moves)
        modes, plans = self.live(2*3600, check=never_the_editor)
        plans.discard(None)
        self.assertGreaterEqual(len(plans), 5, plans)
        self.assertTrue(modes & {"doze", "asleep"}, "he takes a nap of his own")
        self.assertTrue(DESK.left <= self.pet.x <= DESK.right)

    def test_builds_stairs_and_climbs_them(self):
        self.mind.needs.update(energie=1, verveling=1)
        self.mind.mood, self.mind.strength = "ondernemend", 1
        self.pet.mode = "idle"
        self.desk["idle"] = 500                 # the user is away: only the old taboo counts
        self.live(1)                            # he has looked around once
        steps = self.planner.plan_trap(self.now)
        self.assertTrue(steps)
        self.planner.plan, self.planner.steps, self.planner.total = "trap", plans_module.deque(steps), len(steps)
        self.planner.plan_started = self.now
        climbed, built = set(), []

        def watch():
            if self.pet.platform:
                climbed.add(self.pet.platform[0])
            if self.planner.construction and not built:
                built.extend(self.planner.construction)
        self.live(120, check=watch)
        stairs = [h for h, _ in built]
        self.assertEqual(len(stairs), 2)
        self.assertNotIn(101, stairs)
        lower, upper = (goal for _, goal in built)
        self.assertLess(upper.top, lower.top)
        self.assertTrue(set(stairs) <= climbed, "he climbed both steps")
        moved = len(self.planner.originals)   # the stairs, and maybe a window he cleared aside afterwards
        self.assertGreaterEqual(moved, 2)
        self.assertEqual(self.planner.restore_windows(), moved)

    def test_breaking_his_stairs_upsets_him(self):
        self.planner.construction = [(102, self.world.windows[102]), (103, self.world.windows[103])]
        self.live(2)
        del self.world.windows[103]
        self.live(3)
        self.assertEqual(self.planner.construction, [])
        self.assertIn(self.mind.mood, ("verdrietig", "knorrig"))
        self.assertTrue(any(event == "bouwwerk_weg" for _, event in self.mind.log))

    def test_a_new_window_makes_him_curious(self):
        self.live(2)
        self.world.windows[105] = win.Rect(500, 300, 1300, 800)
        self.live(2)
        self.assertEqual(self.mind.mood, "nieuwsgierig")
        self.assertEqual(self.planner.facts(self.now)["nieuw_venster"], True)

    def test_he_furnishes_his_room_and_minds_when_it_is_cleared(self):
        self.mind.needs.update(nestdrang=1)
        steps = self.planner.plan_kamer(self.now)
        self.planner.plan, self.planner.steps, self.planner.total = "kamer", plans_module.deque(steps), len(steps)
        self.planner.plan_started = self.now
        self.live(60)
        self.assertGreaterEqual(len(self.mind.room), 2)
        self.assertTrue(self.planner.clear_room(self.now))
        self.assertEqual(self.mind.room, [])
        self.assertEqual(self.mind.mood, "verdrietig")
        self.assertIsNotNone(self.planner.reaction)

    def test_he_starts_with_a_clean_desktop(self):
        self.mind.room = ["kussen", "lampje"]
        planner = plans_module.Planner(self.pet, self.mind, desktop=False)
        self.assertEqual((planner.room_props, self.mind.room), ({}, []))
        self.assertFalse(planner.facts(self.now)["kamer_mist"], "no furniture right at the start")
        self.assertTrue(planner.facts(self.now + plans_module.ROOM_AFTER)["kamer_mist"])

    def test_a_nap_is_not_broken_by_typing(self):
        self.pet.nap(self.now, 60)
        self.live(30)
        self.assertIn(self.pet.mode, ("doze", "asleep"))
        modes, _ = self.live(40)
        self.assertIn("waking", modes)

    def test_switched_off_he_moves_no_windows(self):
        self.planner.build = False
        self.live(30*60)
        self.assertEqual(self.world.moves, [])

    def test_the_taboo_follows_the_window_you_used(self):
        self.live(2)
        self.assertTrue(self.planner.taboo_window(101, self.now))
        self.assertNotIn(101, [h for h, _ in self.planner.movable(self.now)])
        self.world.foreground = 102
        self.desk["idle"] = 500
        self.live(plans_module.TABOO_SECONDS + 5)
        self.assertFalse(self.planner.taboo_window(101, self.now))

if __name__ == "__main__":
    unittest.main()
