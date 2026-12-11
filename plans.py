"""Wuzzy's own plans: multi-step projects chosen by his mood and needs.

The planner drives the pet whenever he is idle, watches his world (windows that
appear, vanish or move, what he built) and tells the mind what happened.
It never moves the window the user worked in during the last two minutes.
"""
import random
import time
from collections import deque

from mind import PLAN_LABELS
from props import DesktopProp
import windows as win

TABOO_SECONDS = 120
ROOM = ("kussen", "lampje", "plantje")
ROOM_AFTER = 15 * 60           # no furniture in his first quarter of an hour
ROOM_OFFSET = {"kussen": 0, "lampje": -78, "plantje": 84}
HOBBIES = ("read", "coffee", "easel", "craft_blocks", "craft_paper", "craft_wooden_box", "apple", "game")
LOOK = ("telescope", "interact_magnify", "pose_surprised", "peek")
CALM = ("rondhangen", "hobby", "spelen", "verkennen")
STALE = 12*60


class Planner:
    def __init__(self, pet, mind, *, desktop=True):
        self.pet, self.mind, self.desktop = pet, mind, desktop
        self.enabled = True
        self.build = True
        self.plan = None
        self.steps = deque()
        self.total = 0
        self.plan_started = 0.0
        self.wait_until = 0.0
        self.taboo = {}
        self.known = None
        self.changes = deque()
        self.last_busy = -1e9
        self.next_watch = 0.0
        self.last_watch = None
        self.next_save = 0.0
        self.construction = []        # [(hwnd, goal rect)] of his staircase
        self.originals = {}           # hwnd -> rect before he first moved it
        self.room_props = {}
        self.pending_place = None
        self.reaction = None
        self.new_window = None
        pet.planner = self
        pet.on_feeling = self.feel
        # He starts every day with a clean desktop and furnishes his room later on.
        self.mind.room = []
        self.born = None

    # -- the user's work is sacred ----------------------------------------------
    def taboo_window(self, h, now):
        return now - self.taboo.get(h, -1e9) < TABOO_SECONDS

    def movable(self, now):
        result = []
        for h, rect in self.pet.platforms:
            try:
                ok = win.window_style(h) and not win.zoomed(h)
            except (OSError, AttributeError, TypeError):
                ok = False
            if ok and rect.width >= 420 and rect.height >= 300 and not self.taboo_window(h, now):
                result.append((h, rect))
        return result

    # -- feelings ---------------------------------------------------------------
    def feel(self, event, now=None):
        now = time.monotonic() if now is None else now
        mood = self.mind.feel(event)
        if event in ("geschud", "grond_weg", "bouwwerk_weg", "kamer_weg"):
            self.steps.clear()
            self.wait_until = 0.0
            if event != "geschud":   # shaking already shows his anger
                self.reaction = (self.mind.mood_clip(), 2.8)
        elif event == "nieuw_venster" and self.plan in CALM:
            self.steps.clear()
            self.wait_until = 0.0
        return mood

    # -- driving the pet ----------------------------------------------------------
    def drive(self, now):
        """Called while he is idle. True when it started something."""
        pet = self.pet
        if self.pending_place:
            self.materialize(*self.pending_place)
            self.pending_place = None
        if self.reaction:
            action, seconds = self.reaction
            self.reaction = None
            pet.preview(action, seconds, now=now)
            return pet.mode != "idle"
        if now < self.wait_until:
            return False
        if pet.world.start_cleanup(now=now, due=True):
            return True
        if self.steps and now - self.plan_started > STALE:
            self.steps.clear()
        if not self.steps:
            if self.plan:
                self.finished(self.plan)
                self.plan = None
            self.new_plan(now)
        while self.steps:
            step = self.steps.popleft()
            result = self.run(step, now)
            if result == "started":
                return pet.mode != "idle"
            if result == "wait":
                return False
            if result == "fail":
                self.steps.clear()
                self.plan = None
                self.mind.feel("plan_mislukt")
                pet.preview(self.mind.mood_clip(), 2.4, now=now)
                return pet.mode != "idle"
        return False

    def finished(self, plan):
        """A plan done stills the need it was for."""
        relief = {"verkennen": {"nieuwsgierigheid": -.45}, "bekijken": {"nieuwsgierigheid": -.35},
                  "uitkijken": {"nieuwsgierigheid": -.3, "verveling": -.15},
                  "hobby": {"verveling": -.3}, "spelen": {"verveling": -.35, "energie": -.05},
                  "trap": {"verveling": -.5, "energie": -.1}, "ruimte": {"verveling": -.3},
                  "dutje": {"energie": .2}}.get(plan, {})
        for need, delta in relief.items():
            self.mind.needs[need] = min(1.0, max(0.0, self.mind.needs[need] + delta))
        self.mind.feel("bouwen_klaar" if plan == "trap" else "plan_klaar")

    def facts(self, now):
        pet = self.pet
        if self.born is None:
            self.born = now
        movable = self.movable(now) if self.build else []
        fresh = self.new_window and now - self.new_window[1] < 90 and win.valid(self.new_window[0])
        return {
            "vensters": len(movable),
            "bouwen": self.build,
            "hoog_venster": self.high_window() is not None,
            "kamer_mist": len(self.mind.room) < len(ROOM) and now - self.born >= ROOM_AFTER,
            "kamer": bool(self.mind.room),
            "stil": pet.inactive_for >= 300,
            "avond": pet.period == "Avond",
            "nieuw_venster": bool(fresh),
        }

    def new_plan(self, now):
        plan = self.mind.choose_plan(self.facts(now))
        steps = getattr(self, "plan_" + plan)(now)
        if not steps:
            plan, steps = "rondhangen", self.plan_rondhangen(now)
        self.plan, self.steps, self.total = plan, deque(steps), len(steps)
        self.plan_started = now

    def status(self):
        label = self.mind.label()
        if not self.plan:
            return label, "Even nadenken"
        done = self.total - len(self.steps)
        return label, f"{PLAN_LABELS[self.plan]} ({min(done, self.total)}/{self.total})"

    # -- geometry helpers -----------------------------------------------------------
    def home_x(self):
        area = self.pet.area
        if self.mind.home is None:
            self.mind.home = random.choice((.16, .22, .78, .84))
        return area.left + self.mind.home * area.width

    def spot(self, kind):
        return self.home_x() + self.pet.u(ROOM_OFFSET[kind])

    def high_window(self):
        area, pet = self.pet.area, self.pet
        options = [(rect.top, h) for h, rect in pet.platforms
                   if area.top + 110 <= rect.top <= area.bottom - 220 and rect.width >= 300
                   and not (pet.platform and pet.platform[0] == h)]
        return min(options)[1] if options else None

    # -- plans ----------------------------------------------------------------------
    def plan_dutje(self, now):
        if self.pet.platform and self.mind.mood == "tevreden":
            return [("play", "yawn", 3), ("nap", random.uniform(240, 720))]
        home = self.spot("kussen") if "kussen" in self.mind.room else self.home_x()
        return [("down",), ("walk", home), ("play", "yawn", 3), ("nap", random.uniform(240, 720))]

    def plan_verkennen(self, now):
        area = self.pet.area
        bin_ = self.mind.least_visited()
        x = area.left + (bin_ + .5) / 8 * area.width
        return [("down",), ("walk", x), ("visit",), ("play", random.choice(LOOK), 5),
                ("idle", random.uniform(30, 70)), ("play", random.choice(LOOK), 4),
                ("play", self.mind.mood_clip(), 3), ("idle", random.uniform(20, 50))]

    def plan_bekijken(self, now):
        if not self.new_window:
            return []
        h = self.new_window[0]
        self.new_window = None
        rect = win.window_rect(h) if win.valid(h) else None
        if rect is None:
            return []
        steps = [("down",), ("walk", rect.center[0]), ("play", "pose_surprised", 2.5)]
        if rect.top > self.pet.area.top + 110:
            steps += [("climb", h), ("play", random.choice(("telescope", "interact_magnify")), 4)]
        return steps + [("play", self.mind.mood_clip(), 3)]

    def plan_uitkijken(self, now):
        h = self.high_window()
        if h is None:
            return []
        return [("climb", h), ("play", "telescope", 8), ("idle", random.uniform(40, 90)),
                ("play", self.mind.mood_clip(), 4), ("idle", random.uniform(40, 100))]

    def plan_trap(self, now):
        windows = sorted(self.movable(now), key=lambda item: item[1].width*item[1].height)[:2]
        if len(windows) < 2:
            return []
        area = self.pet.area
        step = max(260, min(340, round(area.height * .28)))
        width = max(440, round(area.width * .30))
        offset = round(width * .55)
        # Room beside the stairs for him to stand while he pushes or pulls a window.
        margin = max(round(area.width * .06), self.pet.u(170))
        # Always rising to the right (he lands on each window's left part),
        # built on the side away from his home.
        if self.mind.home is None or self.mind.home > .5:
            lower_left = area.left + margin
        else:
            lower_left = area.right - margin - offset - width
        (ha, _), (hb, _) = windows
        lower = win.Rect(lower_left, area.bottom - step, lower_left + width, area.bottom)
        upper = win.Rect(lower_left + offset, area.bottom - 2*step, lower_left + offset + width, area.bottom)
        return [("down",), ("move", ha, lower), ("move", hb, upper), ("built", [(ha, lower), (hb, upper)]),
                ("play", "pose_cheer", 2), ("climb", ha), ("play", "satisfied", 2), ("climb", hb),
                ("play", "delight", 3), ("idle", random.uniform(20, 40))]

    def plan_kamer(self, now):
        missing = [kind for kind in ROOM if kind not in self.mind.room]
        if not missing:
            return []
        steps = [("down",)]
        for kind in missing[:2]:
            steps += [("walk", self.spot(kind) - self.pet.u(62)), ("place", kind)]
        return steps + [("walk", self.spot("kussen")), ("play", "satisfied", 3)]

    def plan_hobby(self, now):
        hobby = random.choice(HOBBIES + (("tend_plant",) if "plantje" in self.mind.room else ()))
        home = self.spot("kussen") if "kussen" in self.mind.room else self.home_x()
        return [("down",), ("walk", home), ("play", hobby, random.uniform(60, 150)), ("idle", random.uniform(15, 40)),
                ("play", self.mind.mood_clip(), 3)]

    def plan_ruimte(self, now):
        windows = self.movable(now)
        if not windows:
            return []
        h, rect = max(windows, key=lambda item: item[1].width*item[1].height)
        area = self.pet.area
        if rect.width > area.width*.55 or rect.height > area.height*.6:
            width, height = max(440, round(rect.width*.75)), max(320, round(rect.height*.8))
            goal = win.Rect(rect.left, rect.top, rect.left + width, rect.top + height)
        else:
            to_right = rect.center[0] > area.center[0]
            left = area.right - rect.width - 12 if to_right else area.left + 12
            goal = win.Rect(left, rect.top, left + rect.width, rect.bottom)
        if abs(goal.left-rect.left) < 30 and goal.width == rect.width:
            return []
        return [("down",), ("move", h, goal), ("play", random.choice(("satisfied", "pose_cheer")), 2.5)]

    def plan_spelen(self, now):
        pet = self.pet
        return [("down",), ("play", pet.choices.choose("play"), None), ("idle", random.uniform(10, 25)),
                ("play", pet.choices.choose("play"), None), ("play", pet.choices.choose("play"), None),
                ("idle", random.uniform(20, 40))]

    def plan_rondhangen(self, now):
        return [("play", self.mind.mood_clip(), 4), ("idle", random.uniform(50, 110)),
                ("play", self.mind.mood_clip(), 4), ("idle", random.uniform(40, 90))]

    # -- steps ------------------------------------------------------------------------
    def run(self, step, now):
        pet, kind = self.pet, step[0]
        if kind == "down":
            return "started" if pet.platform and pet.jump_down(now) else "skip"
        if kind == "walk":
            return "started" if pet.walk_to(step[1], now) else "skip"
        if kind == "play":
            action, seconds = step[1], step[2]
            if action not in pet.library.catalog:
                return "skip"
            if seconds is None and not pet.library.catalog[action].get("stride"):
                seconds = 6
            pet.preview(action, seconds, now=now)
            return "started"
        if kind == "idle":
            self.wait_until = now + step[1]
            return "wait"
        if kind == "nap":
            return "started" if pet.nap(now, step[1]) else "skip"
        if kind == "visit":
            area = pet.area
            self.mind.visit((pet.x - area.left) / max(1, area.width))
            return "skip"
        if kind == "climb":
            h = step[1]
            if not win.valid(h) or win.iconic(h):
                return "fail" if self.plan == "trap" else "skip"
            return "started" if pet.climb_window(h, now) else "skip"
        if kind == "move":
            h, goal = step[1], step[2]
            if not win.valid(h) or self.taboo_window(h, now) or win.zoomed(h) or not self.build:
                return "fail"
            before = win.window_rect(h)
            if before is None:
                return "fail"
            self.originals.setdefault(h, before)
            if any(h == part for part, _ in self.construction):
                self.construction = []   # rebuilding with his own hands is no loss
            return "started" if pet.world.start_move(h, goal, now) else "fail"
        if kind == "built":
            self.construction = list(step[1])
            return "skip"
        if kind == "place":
            pet.preview("carry_box", 1.4, now=now)
            self.pending_place = (step[1], pet.x + pet.direction * pet.u(62))
            return "started"
        return "skip"

    # -- his room ----------------------------------------------------------------------
    def materialize(self, kind, x=None):
        pet = self.pet
        if kind in self.room_props:
            return
        x = self.spot(kind) if x is None else x
        x = min(max(x, pet.area.left + pet.u(30)), pet.area.right - pet.u(30))
        width = {"kussen": 62, "lampje": 36, "plantje": 42}[kind]
        self.room_props[kind] = DesktopProp(kind, x, pet.area.bottom, float("inf"), None, pet.visible,
                                            self.desktop, width=pet.u(width))
        if kind not in self.mind.room:
            self.mind.room.append(kind)

    def restore_room(self):
        for kind in list(self.mind.room):
            if kind in ROOM:
                self.materialize(kind)

    def clear_room(self, now=None):
        """The user tidied his room away. He minds."""
        had = bool(self.room_props)
        for prop in self.room_props.values():
            prop.close()
        self.room_props.clear()
        self.mind.room = []
        if had:
            self.feel("kamer_weg", now)
        return had

    def restore_windows(self):
        """Put every window he moved back where it was."""
        count = 0
        for h, rect in self.originals.items():
            if win.valid(h) and win.move_window(h, rect.left, rect.top, rect.width, rect.height):
                count += 1
        self.originals.clear()
        self.construction = []
        return count

    def show(self, visible):
        for prop in self.room_props.values():
            prop.show(visible)

    # -- watching his world --------------------------------------------------------------
    def watch(self, now):
        if now < self.next_watch:
            return
        self.next_watch = now + 1.0
        pet = self.pet
        dt = 0 if self.last_watch is None else now - self.last_watch
        self.last_watch = now
        if pet.inactive_for < 1.5:
            try:
                foreground = win.foreground()
            except (OSError, AttributeError):
                foreground = None
            if foreground:
                self.taboo[foreground] = now
        for h in [h for h, t in self.taboo.items() if now - t > TABOO_SECONDS]:
            del self.taboo[h]
        current = dict(pet.platforms)
        if self.known is None:
            self.known = current
        else:
            moving = pet.world.window[0] if pet.mode in ("window_approach", "window_act") and pet.world.window else None
            for h in current.keys() - self.known.keys():
                self.changes.append(now)
                self.new_window = (h, now)
                self.feel("nieuw_venster", now)
            for h in self.known.keys() - current.keys():
                self.changes.append(now)
            for h, rect in current.items():
                old = self.known.get(h)
                if old and h != moving and (abs(rect.left-old.left) > 40 or abs(rect.top-old.top) > 40):
                    self.changes.append(now)
            self.check_construction(current, moving, now)
            self.known = current
        while self.changes and now - self.changes[0] > 60:
            self.changes.popleft()
        if len(self.changes) >= 6 and now - self.last_busy > 300:
            self.last_busy = now
            self.feel("druk", now)
        if pet.mode in ("doze", "asleep", "waking", "vanish", "away", "appear"):
            activity = "slaap"
        elif pet.mode in ("step", "roam", "turn", "window_approach", "window_act", "ascend", "prop_carry") \
                or self.plan in ("trap", "ruimte", "kamer"):
            activity = "actief"
        elif self.plan in ("hobby", "spelen", "uitkijken", "verkennen", "bekijken"):
            activity = "bezig"
        else:
            activity = "rust"
        self.mind.update(dt, activity=activity, evening=pet.period == "Avond",
                         room_complete=len(self.mind.room) >= len(ROOM))
        self.show(pet.visible)
        if now >= self.next_save:
            self.next_save = now + 30
            self.mind.save()

    def check_construction(self, current, moving, now):
        if not self.construction or moving:
            return
        for h, goal in self.construction:
            rect = current.get(h)
            if rect is None or abs(rect.left-goal.left) > 60 or abs(rect.top-goal.top) > 60:
                self.construction = []
                self.feel("bouwwerk_weg", now)
                return

    def close(self):
        self.mind.save()
        for prop in self.room_props.values():
            prop.close()
