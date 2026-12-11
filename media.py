"""What is playing, read from Windows' media controls (Spotify, browsers, players).

There is no audio level meter: whether music plays comes from the playback
state alone, which costs next to nothing.
"""
import base64
import json
import logging
import os
from pathlib import Path
import subprocess
from threading import Thread
import time

import windows as win

PLAYING_ENERGY = .08  # music that plays counts as lively enough to dance now and then


def media_kind(row, context):
    if row.get("state") != "Playing":
        return ""
    kind = row.get("kind", "").casefold()
    source = row.get("source", "").casefold()
    if kind == "video":
        return "Video"
    if kind == "music" or any(name in source for name in ("spotify", "music", "foobar", "tidal")):
        return "Muziek"
    if context == "Muziek" or (row.get("artist") and row.get("title")):
        return "Muziek"
    return "Media"


class MediaWatch:
    def __init__(self):
        self.worker = None
        self.process = None
        self.row = {}
        self.observed_at = 0.0
        self.next_retry = 0.0
        self.next_check = 0.0

    def ensure(self, now):
        if now < self.next_check:
            return
        self.next_check = now + 1
        if self.process is not None and self.process.poll() is None:
            return
        if now < self.next_retry:
            return
        self.next_retry = now + 30
        script = f"$ParentId = {os.getpid()}\n" + Path(__file__).with_name("read_media.ps1").read_text(encoding="utf-8-sig")
        command = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            process = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except OSError:
            return
        if not win.bind_child(process):
            logging.getLogger("wuzzy").warning("Mediascript niet aan Wuzzy gekoppeld; het stopt zelf als Wuzzy weg is.")
        self.process = process
        self.worker = Thread(target=self.read_rows, args=(process,), daemon=True, name="Windows-media")
        self.worker.start()

    def read_rows(self, process):
        with process.stdout as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if process is self.process and isinstance(row, dict):
                    self.row, self.observed_at = row, time.monotonic()

    def poll(self, now, context):
        self.ensure(now)
        row = self.row if now - self.observed_at < 6 else {}
        kind = media_kind(row, context)
        label = " · ".join(str(row.get(key, "")).strip()[:65] for key in ("title", "artist") if row.get(key))
        return kind, label, PLAYING_ENERGY if kind == "Muziek" else 0.0, 0.0

    def close(self):
        process, self.process = self.process, None
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(1)
            except subprocess.TimeoutExpired:
                pass
        self.row = {}
        self.observed_at = self.next_retry = self.next_check = 0
