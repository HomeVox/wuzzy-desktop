"""New Windows notifications, read from Windows' own notification list.

Read-only and local: Wuzzy only looks at which app sent something and,
if you allow it, the first line of the text. Nothing is stored or sent.
"""
import logging
import os
from pathlib import Path
import sqlite3
from xml.etree import ElementTree

DATABASE = Path(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db"))
QUERY = """
    select n.[Order], h.PrimaryId, n.Payload,
           (select AssetValue from HandlerAssets a where a.HandlerId = h.RecordId and a.AssetKey = 'DisplayName')
    from Notification n join NotificationHandler h on h.RecordId = n.HandlerId
    where n.[Order] > ? and n.Type = 'toast' order by n.[Order]
"""
SKIP = ("Windows.", "Microsoft.Windows.")  # system tips and opt-out prompts


def app_name(primary_id, display_name):
    """A readable name: 'Outlook' from 'Microsoft.Office.OUTLOOK.EXE.15'."""
    if display_name and not display_name.startswith(("@", "ms-resource:")):
        return display_name.strip()[:40]
    package, _, entry = primary_id.partition("!")
    name = entry if entry and entry.casefold() not in ("app", "application") else package.split("_")[0]
    parts = [p for p in name.split(".") if p and p.upper() not in ("EXE", "APP", "MICROSOFT")]
    parts = [p for p in parts if not p.isdigit() and len(p) < 20] or [name]
    word = parts[-1] if len(parts[-1]) > 2 else parts[0]
    word = word.removesuffix("Desktop") or word
    if word.startswith("MS") and word[2:3].isupper():
        word = word[2:]
    return (word if any(c.islower() for c in word) else word.capitalize())[:40]


def first_line(payload):
    if not payload:
        return ""
    try:
        root = ElementTree.fromstring(payload if isinstance(payload, str) else payload.decode("utf-8", "replace"))
    except ElementTree.ParseError:
        return ""
    texts = [" ".join(t.text.split()) for t in root.iter("text") if t.text and t.text.strip()]
    return texts[0][:70] if texts else ""


class NotificationWatch:
    def __init__(self, database=DATABASE):
        self.database = database
        self.last = None          # highest Order seen; old notifications are never replayed
        self.next_check = 0.0
        self.failed = False

    def read(self, after):
        with sqlite3.connect(f"file:{self.database.as_posix()}?mode=ro", uri=True, timeout=.2) as con:
            if after is None:
                return con.execute("select coalesce(max([Order]), 0) from Notification").fetchone()[0], []
            rows = con.execute(QUERY, (after,)).fetchall()
        found = [{"app": app_name(primary, display), "text": first_line(payload)}
                 for _, primary, payload, display in rows if not primary.startswith(SKIP)]
        return (rows[-1][0] if rows else after), found

    def poll(self, now):
        """New notifications since the last call, at most every two seconds."""
        if now < self.next_check:
            return []
        self.next_check = now + 2
        try:
            self.last, found = self.read(self.last)
        except (sqlite3.Error, OSError) as error:
            if not self.failed:
                logging.getLogger("wuzzy").warning("Meldingen lezen lukt niet: %s", error)
            self.failed = True
            self.next_check = now + 60
            return []
        self.failed = False
        return found
