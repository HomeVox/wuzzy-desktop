"""settings.json: broken input never crashes Wuzzy and valid input survives."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import wuzzy

v = wuzzy.validate_settings


class ValidateSettingsTest(unittest.TestCase):
    def test_non_dict_gives_empty_settings(self):
        for data in (None, [1, 2], "tekst", 5):
            self.assertEqual(v(data), {})

    def test_wrong_types_fall_back_to_defaults(self):
        clean = v({"notify_text": 1, "long_after": "abc", "long_seconds": 999, "pace": 5,
                   "motion_speed": None, "presence": "soms"})
        self.assertIs(clean["notify_text"], False)  # 1 is not a bool
        self.assertEqual((clean["long_after"], clean["long_seconds"]), (90, 15))
        self.assertEqual((clean["pace"], clean["motion_speed"], clean["presence"]),
                         ("Standaard", "100%", "Op bezoek"))

    def test_bool_is_not_a_number(self):
        self.assertEqual(v({"long_after": True})["long_after"], 90)

    def test_reminders_are_filtered_trimmed_and_sorted(self):
        clean = v({"reminders": [
            {"label": "zonder tijd"}, {"when": "nu", "label": "tekst als tijd"},
            {"when": float("inf"), "label": "oneindig"}, 5, {"when": 20, "label": "   "},
            {"when": 30, "label": " b "}, {"when": 10, "label": "a" * 300},
        ]})
        self.assertEqual([r["when"] for r in clean["reminders"]], [10.0, 30.0])
        self.assertEqual(len(clean["reminders"][0]["label"]), 180)
        self.assertEqual(clean["reminders"][1]["label"], "b")
        self.assertEqual(v({"reminders": "geen lijst"})["reminders"], [])

    def test_valid_settings_survive_unchanged(self):
        data = {"reminders": [{"when": 5.0, "label": "x"}], "long_after": 120, "long_seconds": 20,
                "pace": "Actief", "motion_speed": "115%", "presence": "Altijd", "visit_every": 30,
                "visit_length": 10, "notify_text": True, "toekomstig": {"blijft": 1}}
        self.assertEqual(v(data), data)

    def test_missing_or_corrupt_file_loads_defaults(self):
        folder = Path(tempfile.mkdtemp())
        with mock.patch.object(wuzzy, "DATA", folder / "settings.json"):
            self.assertEqual(wuzzy.load_settings()["pace"], "Standaard")
            (folder / "settings.json").write_text("{kapot", encoding="utf-8")
            self.assertEqual(wuzzy.load_settings()["long_after"], 90)

    def test_save_then_load_round_trip(self):
        folder = Path(tempfile.mkdtemp())
        with mock.patch.object(wuzzy, "DATA", folder / "settings.json"):
            wuzzy.save_settings(v({"pace": "Rustig", "presence": "Altijd"}))
            loaded = wuzzy.load_settings()
            self.assertEqual((loaded["pace"], loaded["presence"]), ("Rustig", "Altijd"))
            self.assertEqual(list(folder.iterdir()), [folder / "settings.json"], "geen tijdelijke bestanden over")
            json.loads((folder / "settings.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
