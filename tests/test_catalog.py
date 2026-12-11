"""Animation catalogue: files, groups and every clip name the code asks for."""
import json
import re
import unittest
from collections import Counter

from tests.helpers import ROOT

import animation
import pet
import world

CATALOG = {e["id"]: e for e in json.loads((ROOT / "animations.json").read_text(encoding="utf-8"))}
SOURCE = {name: (ROOT / name).read_text(encoding="utf-8")
          for name in ("pet.py", "world.py", "wuzzy.py", "plans.py", "mind.py", "animation.py")}
PLACEHOLDER = "Een complete variant uit Wuzzy"


def code_actions():
    """Clip names the code plays by name."""
    names = set()
    for text in SOURCE.values():
        names |= set(re.findall(r'(?:preview|library\.(?:request|prefetch|get))\(\s*"([a-z][a-z0-9_]*)"', text))
        names |= set(re.findall(r'enter\(\s*"[a-z_]+"\s*,\s*now\s*,\s*"([a-z][a-z0-9_]*)"', text))
        names |= set(re.findall(r'"(pull_glass|push_glass|sweep_floor|throw_trash|profile_walk_stop|'
                                r'trans_stand_to_step|profile_start)"', text))
    names |= set(pet.GESTURES) | set(pet.PHASE_MATCH_ACTIONS) | set(world.PROP_ACTIONS.values())
    names |= animation.PINNED | animation.GROUND_LOCK
    names |= {"desk_work", "read", "interact_magnify", "interact_books_wave", "music"}
    return names


def code_groups():
    groups = set()
    for text in SOURCE.values():
        groups |= set(re.findall(r'choose\(\s*"([a-z\-]+)"', text))
    return groups | {group for group, _ in pet.IDLE_SEQUENCE if group != "idle"} | {
        "fall", "fall-close", "dance", "listen", "evening", "rest", "morning", "quiet", "play"}


class CatalogTest(unittest.TestCase):
    def test_every_clip_has_a_file_and_no_file_is_orphaned(self):
        files = {p.stem for p in (ROOT / "assets").glob("*.webp")}
        self.assertEqual(sorted(set(CATALOG) - files), [], "clips zonder bestand")
        self.assertEqual(sorted(files - set(CATALOG)), [], "bestanden zonder clip")

    def test_required_fields(self):
        required = ("label", "category", "context", "support", "once", "frame_ms", "groups")
        broken = [name for name, e in CATALOG.items() if any(k not in e for k in required)]
        self.assertEqual(broken, [])
        self.assertEqual([n for n, e in CATALOG.items() if e["support"] not in ("feet", "hands", "air")], [])

    def test_labels_are_unique_within_a_category(self):
        # The picker maps label -> clip, so a duplicate label hides a clip.
        labels = Counter((e["category"], e["label"]) for e in CATALOG.values() if not e.get("cropped"))
        self.assertEqual([key for key, count in labels.items() if count > 1], [])

    def test_every_clip_the_code_names_exists(self):
        handled = {"curious", "idle"} | {n for n, e in CATALOG.items() if e.get("cropped")}
        missing = sorted(name for name in code_actions() if name not in CATALOG and name not in handled)
        self.assertEqual(missing, [])

    def test_every_group_the_code_uses_has_clips(self):
        filled = Counter(g for e in CATALOG.values() for g in e["groups"])
        self.assertEqual(sorted(g for g in code_groups() if not filled[g]), [])

    def test_group_clips_are_playable(self):
        cropped = [n for n, e in CATALOG.items() if e.get("cropped") and e["groups"]]
        self.assertEqual(cropped, [], "geknipte clips horen in geen groep")

    @unittest.expectedFailure  # Verbeterplan 4.1: remove when the contexts are written.
    def test_no_placeholder_context(self):
        self.assertEqual([n for n, e in CATALOG.items() if e["context"].startswith(PLACEHOLDER)], [])


if __name__ == "__main__":
    unittest.main()
