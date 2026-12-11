"""Reading new Windows notifications from a copy of Windows' notification list."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import notifications as N

SCHEMA = """
create table NotificationHandler (RecordId integer primary key, PrimaryId text);
create table HandlerAssets (HandlerId integer, AssetKey text, AssetValue text);
create table Notification ([Order] integer primary key, HandlerId integer, Type text, Payload blob);
"""


def toast(*lines):
    return ("<toast><visual><binding template='ToastGeneric'>"
            + "".join(f"<text>{line}</text>" for line in lines) + "</binding></visual></toast>").encode()


class NotificationTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "wpndatabase.db"
        self.db = sqlite3.connect(self.path)
        self.db.executescript(SCHEMA)
        self.db.executemany("insert into NotificationHandler values (?,?)",
                            [(1, "Microsoft.Office.OUTLOOK.EXE.15"), (2, "Windows.ActionCenter.SmartOptOut"),
                             (3, "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"), (4, "Custom!Thing")])
        self.db.execute("insert into HandlerAssets values (4,'DisplayName','Mijn App')")
        self.add(1, "Oud bericht")
        self.addCleanup(self.db.close)
        self.watch = N.NotificationWatch(self.path)

    def add(self, handler, *lines, kind="toast"):
        self.db.execute("insert into Notification (HandlerId, Type, Payload) values (?,?,?)",
                        (handler, kind, toast(*lines)))
        self.db.commit()

    def test_only_new_notifications_and_no_system_tips(self):
        self.assertEqual(self.watch.poll(0), [])          # baseline: old ones are skipped
        self.add(1, "Vergadering", "om drie uur")
        self.add(2, "Tip")
        self.add(3, "Hoi")
        self.add(4, "Klaar", kind="toastCondensed")
        self.assertEqual(self.watch.poll(1), [])          # within two seconds: not yet
        found = self.watch.poll(3)
        self.assertEqual(found, [{"app": "Outlook", "text": "Vergadering"}, {"app": "WhatsApp", "text": "Hoi"}])
        self.assertEqual(self.watch.poll(6), [])

    def test_display_name_wins(self):
        self.watch.poll(0)
        self.add(4, "Klaar")
        self.assertEqual(self.watch.poll(3), [{"app": "Mijn App", "text": "Klaar"}])

    def test_missing_database_is_quiet(self):
        watch = N.NotificationWatch(self.path.with_name("weg.db"))
        self.assertEqual(watch.poll(0), [])
        self.assertTrue(watch.failed)
        self.assertGreaterEqual(watch.next_check, 60)

    def test_names(self):
        for primary, name in (("OpenAI.Codex_2p2nqsd0c76g0!App", "Codex"), ("MSTeams_8wekyb3d8bbwe!MSTeams", "Teams"),
                              ("Chrome", "Chrome"), ("Claude_pzs8sxrjxfjjc!Claude", "Claude")):
            self.assertEqual(N.app_name(primary, None), name)
        self.assertEqual(N.first_line(b"<toast>kapot"), "")
        self.assertEqual(N.first_line(None), "")


if __name__ == "__main__":
    unittest.main()
