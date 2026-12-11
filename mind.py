"""Wuzzy's inner life: needs that drift slowly, moods that linger, a colour for the day.

Pure logic, no Windows calls: the planner feeds it events and asks it what to do.
Times are in seconds; ``wall`` is ``time.time()`` (survives restarts).
"""
import json
import random
import time
from pathlib import Path

NEEDS = ("energie", "verveling", "nieuwsgierigheid", "nestdrang")

# mood: label, clips that show it, idle flavour
MOODS = {
    "tevreden":     ("Tevreden", ("satisfied", "idle_hd", "coffee")),
    "blij":         ("Blij", ("happy", "pose_cheer", "delight")),
    "ondernemend":  ("Ondernemend", ("pose_cheer", "simple_gesture", "interact_eureka")),
    "nieuwsgierig": ("Nieuwsgierig", ("pose_surprised", "telescope", "interact_magnify")),
    "verveeld":     ("Verveeld", ("bored", "pose_bored", "slump")),
    "knorrig":      ("Knorrig", ("frown", "sulk", "pose_angry")),
    "verdrietig":   ("Verdrietig", ("sad", "pose_sad", "worry")),
    "slaperig":     ("Slaperig", ("yawn", "slump", "pillow_rest")),
}
WARM = ("tevreden", "blij", "ondernemend", "nieuwsgierig")

# event: (mood, strength, half-life in minutes, need changes)
EVENTS = {
    "geschud":        ("knorrig", .9, 40, {"energie": -.05}),
    "grond_weg":      (None, .7, 30, {"verveling": .1}),        # his window vanished under him
    "bouwwerk_weg":   (None, .8, 45, {"verveling": .25}),       # someone broke what he built
    "kamer_weg":      ("verdrietig", .85, 60, {"nestdrang": 1.0}),
    "nieuw_venster":  ("nieuwsgierig", .5, 12, {"nieuwsgierigheid": .35}),
    "muziek":         ("blij", .55, 20, {"verveling": -.2}),
    "druk":           ("knorrig", .45, 15, {"energie": -.05}),
    "plan_klaar":     ("tevreden", .3, 20, {}),
    "bouwen_klaar":   ("blij", .75, 45, {"verveling": -.5}),
    "plan_mislukt":   ("knorrig", .35, 12, {}),
    "uitgerust":      (None, 0, 1, {"energie": .5}),
    "zon":            ("ondernemend", .5, 90, {}),
    "regen":          ("tevreden", .4, 90, {"nestdrang": .3}),
    "sneeuw":         ("blij", .6, 90, {"nieuwsgierigheid": .3}),
    "onweer":         ("verdrietig", .4, 60, {}),
}
DAY_TONES = ("opgewekt", "rustig", "dromerig", "eigenwijs")
TONE_MOOD = {"opgewekt": "blij", "rustig": "tevreden", "dromerig": "slaperig", "eigenwijs": "ondernemend"}

PLANS = ("dutje", "verkennen", "bekijken", "uitkijken", "trap", "kamer", "hobby", "ruimte", "spelen", "rondhangen")
PLAN_LABELS = {
    "dutje": "Een dutje doen", "verkennen": "Op verkenning", "bekijken": "Nieuw venster bekijken",
    "uitkijken": "Uitkijken vanaf een venster", "trap": "Een trap bouwen", "kamer": "Zijn kamer inrichten",
    "hobby": "Thuis een hobby", "ruimte": "Ruimte maken", "spelen": "Spelen", "rondhangen": "Rondhangen",
}


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


class Mind:
    def __init__(self, path=None, rng=None):
        self.path = Path(path) if path else None
        self.rng = rng or random.Random()
        self.needs = {"energie": .8, "verveling": .3, "nieuwsgierigheid": .5, "nestdrang": .6}
        self.mood, self.strength, self.half_life = "tevreden", .4, 30*60
        self.day, self.tone = "", "rustig"
        self.weather = None          # (kind, temperature or None, wall time)
        self.home = None             # share of the main work area's width
        self.room = []               # kinds of furniture he placed at home
        self.visited = {}            # x bin -> wall time of his last visit
        self.last_plan = None
        self.log = []                # recent feelings, for the control window
        self.new_day(time.time())

    # -- time -----------------------------------------------------------------
    def new_day(self, wall):
        day = time.strftime("%Y-%m-%d", time.localtime(wall))
        if day != self.day:
            self.day = day
            self.tone = self.rng.choice(DAY_TONES)

    def update(self, dt, *, activity="rust", evening=False, room_complete=False, wall=None):
        """Drift the needs. activity: 'actief', 'rust' or 'slaap'."""
        dt = clamp(dt, 0, 6*3600)
        minutes = dt/60
        n = self.needs
        if activity == "slaap":
            n["energie"] += minutes/25
        else:
            drain = {"actief": 90, "bezig": 160}.get(activity, 240)
            n["energie"] -= minutes/drain * (1.5 if evening else 1)
        # Doing nothing bores him; doing something he chose does not.
        n["verveling"] += {"rust": minutes/20, "actief": -minutes/20, "bezig": -minutes/70}.get(activity, 0)
        n["nieuwsgierigheid"] += minutes/60
        n["nestdrang"] += minutes/45 if not room_complete else -minutes/30
        for key in NEEDS:
            n[key] = clamp(n[key])
        # Moods fade; underneath, the needs and the day set the baseline.
        self.strength *= .5 ** (dt/max(60, self.half_life))
        if self.strength < .2:
            base = self.baseline()
            # A baseline mood lasts half an hour or more before he re-weighs it.
            self.mood, self.strength, self.half_life = base, .45, self.rng.uniform(25, 60)*60
        self.new_day(time.time() if wall is None else wall)

    def baseline(self):
        """The mood his needs and the day lead to once a feeling has faded."""
        n, tone = self.needs, self.tone
        scores = {
            "slaperig": (.35 - n["energie"]) * 4,
            "verveeld": (n["verveling"] - .55) * 3,
            "nieuwsgierig": (n["nieuwsgierigheid"] - .6) * 3,
            "ondernemend": (n["energie"] - .55) * 1.4 + (n["verveling"] - .25) + (.3 if tone == "eigenwijs" else 0),
            "blij": (n["energie"] - .5) + (.35 if tone == "opgewekt" else 0),
            "tevreden": .15 + (.3 if tone == "rustig" else 0) - n["verveling"] * .3,
            "knorrig": (.2 - n["energie"]) * 2 + (n["verveling"] - .8) * 2,
            "verdrietig": -1,
        }
        if tone == "dromerig":
            scores["slaperig"] += .3
        # A little whim: he is not a thermostat.
        return max(scores, key=lambda mood: scores[mood] + self.rng.uniform(0, .35))

    # -- feelings -------------------------------------------------------------
    def feel(self, event, wall=None):
        """Apply an event; return the mood it caused (or None)."""
        if event not in EVENTS:
            return None
        mood, strength, minutes, changes = EVENTS[event]
        for key, delta in changes.items():
            self.needs[key] = clamp(self.needs[key] + delta)
        if mood is None and strength:
            # Loss hurts a cheerful Wuzzy; a grumpy one gets angrier.
            mood = "verdrietig" if self.mood in WARM else "knorrig"
        if mood == self.mood and strength >= .5:
            # The same feeling again makes it stronger and longer.
            self.strength = max(strength, min(1, self.strength + strength*.4))
            self.half_life = max(self.half_life, minutes*60)
        elif mood and mood != self.mood and strength >= self.strength * .8:
            self.mood, self.strength, self.half_life = mood, strength, minutes*60
        if event in ("zon", "regen", "sneeuw", "onweer"):
            self.weather = (event, self.weather[1] if self.weather else None, time.time() if wall is None else wall)
        self.log = ([(time.time() if wall is None else wall, event)] + self.log)[:12]
        return mood

    def set_weather(self, kind, temperature=None, wall=None):
        wall = time.time() if wall is None else wall
        previous = self.weather[0] if self.weather else None
        self.weather = (kind, temperature, wall)
        if kind and kind != previous and kind in EVENTS:
            self.feel(kind, wall)
        elif kind is None:
            self.weather = (None, temperature, wall)

    def mood_clip(self, avoid=None):
        clips = [c for c in MOODS[self.mood][1] if c != avoid]
        return self.rng.choice(clips or MOODS[self.mood][1])

    def label(self):
        word = MOODS[self.mood][0]
        if self.strength >= .7:
            return f"Erg {word.lower()}"
        return word

    # -- plans ----------------------------------------------------------------
    def weights(self, facts):
        n, mood = self.needs, self.mood
        rainy = self.weather and self.weather[0] in ("regen", "onweer", "sneeuw") and \
            time.time()-self.weather[2] < 6*3600
        w = {
            "dutje": max(0, .4-n["energie"])*7 + (1.5 if facts.get("stil") else 0) + (.5 if facts.get("avond") else 0),
            "verkennen": .3 + n["nieuwsgierigheid"]*1.6 + n["verveling"]*.5,
            "bekijken": 4.0 if facts.get("nieuw_venster") else 0,
            "uitkijken": (.35 + n["nieuwsgierigheid"]*.6) if facts.get("hoog_venster") else 0,
            "trap": (.4 + n["verveling"]*1.6) * n["energie"] if facts.get("bouwen") and facts.get("vensters", 0) >= 2 else 0,
            "kamer": n["nestdrang"]*3 if facts.get("kamer_mist") else 0,
            "hobby": .6 + (.4 if facts.get("kamer") else 0),
            "ruimte": .3 * n["energie"] if facts.get("bouwen") and facts.get("vensters", 0) >= 1 else 0,
            "spelen": (n["energie"]*.6 + n["verveling"]*.6) * (.4 if facts.get("avond") else 1),
            "rondhangen": .8,
        }
        boost = {
            "slaperig": {"dutje": 2.5, "spelen": .3, "trap": .3},
            "ondernemend": {"trap": 2.5, "ruimte": 1.8, "verkennen": 1.4, "rondhangen": .6},
            "nieuwsgierig": {"verkennen": 2, "uitkijken": 1.6},
            "verveeld": {"rondhangen": 1.5, "spelen": 1.4, "trap": 1.4},
            "knorrig": {"ruimte": 3, "spelen": .4, "hobby": .7, "trap": .6},
            "verdrietig": {"hobby": 1.4, "kamer": 1.5, "spelen": .3, "dutje": 1.3},
            "blij": {"spelen": 2.5, "verkennen": 1.2},
            "tevreden": {"hobby": 1.5, "uitkijken": 1.3},
        }.get(mood, {})
        for plan, factor in boost.items():
            w[plan] *= factor
        if rainy:
            w["hobby"] *= 1.6
            w["kamer"] *= 1.4
            w["verkennen"] *= .6
        if self.last_plan in w:
            w[self.last_plan] *= .3
        return w

    def choose_plan(self, facts):
        weights = self.weights(facts)
        plans = [p for p in PLANS if weights[p] > 0]
        plan = self.rng.choices(plans, weights=[weights[p] for p in plans])[0]
        self.last_plan = plan
        return plan

    def least_visited(self, bins=8, wall=None):
        """The x bin (0..bins-1) he has not seen for the longest time."""
        wall = time.time() if wall is None else wall
        ages = [(wall - self.visited.get(str(b), 0), self.rng.random(), b) for b in range(bins)]
        return max(ages)[2]

    def visit(self, share, wall=None, bins=8):
        index = min(bins-1, max(0, int(share*bins)))
        self.visited[str(index)] = time.time() if wall is None else wall

    # -- memory ---------------------------------------------------------------
    def to_dict(self):
        return {"needs": self.needs, "mood": self.mood, "strength": self.strength, "half_life": self.half_life,
                "day": self.day, "tone": self.tone, "weather": self.weather, "home": self.home,
                "room": self.room, "visited": self.visited, "saved": time.time()}

    def load(self):
        if not self.path or not self.path.exists():
            return False
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for key in NEEDS:
                self.needs[key] = clamp(float(data["needs"][key]))
            if data.get("mood") in MOODS:
                self.mood = data["mood"]
                self.strength = clamp(float(data.get("strength", .3)))
                self.half_life = max(60.0, float(data.get("half_life", 1800)))
            self.day, self.tone = str(data.get("day", "")), data.get("tone") if data.get("tone") in DAY_TONES else "rustig"
            weather = data.get("weather")
            self.weather = tuple(weather) if isinstance(weather, list) and len(weather) == 3 else None
            home = data.get("home")
            self.home = clamp(float(home), .05, .95) if isinstance(home, (int, float)) else None
            self.room = [k for k in data.get("room", []) if isinstance(k, str)][:3]
            self.visited = {str(k): float(v) for k, v in dict(data.get("visited", {})).items()}
            # Time passed while he was closed: he slept.
            away = time.time() - float(data.get("saved", time.time()))
            if away > 60:
                self.update(away, activity="slaap", room_complete=len(self.room) >= 3)
            return True
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def save(self):
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
            temp.replace(self.path)
        except OSError:
            pass


def describe(mind):
    """Short status text: mood and strongest need."""
    need = max(NEEDS, key=lambda k: abs(mind.needs[k]-.5))
    return mind.label(), need, round(mind.needs[need]*100)

