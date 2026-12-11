"""The weather in Wuzzy's world, read from the Windows widget panel when it is open.

Read-only: one UI Automation pass in the background, only while the panel is in
front. Nothing is stored except the kind of weather and the temperature.
"""
import base64
import re
import subprocess
import threading
from pathlib import Path

KINDS = (
    ("onweer", ("onweer", "storm", "thunder")),
    ("sneeuw", ("sneeuw", "snow", "hagel")),
    ("regen", ("regen", "bui", "motregen", "rain", "shower", "drizzle")),
    ("mist", ("mist", "nevel", "fog", "haze")),
    ("zon", ("zon", "helder", "sunny", "clear")),
    ("bewolkt", ("bewolk", "cloud", "betrokken", "overcast")),
)
PANEL_APPS = ("widgetboard.exe", "widgets.exe")


def parse(text):
    """(kind or None, temperature or None) from the panel's weather lines."""
    lower = text.casefold()
    temperature = None
    match = re.search(r"(-?\d{1,2})\s*°", text)
    if match:
        temperature = int(match.group(1))
    for kind, words in KINDS:
        if any(word in lower for word in words):
            return kind, temperature
    return None, temperature


class WidgetWeather:
    def __init__(self):
        self.busy = False
        self.result = None
        self.next_read = 0.0

    def poll(self, now, application):
        """Start a read when the panel is in front; return (kind, temperature) once ready."""
        result, self.result = self.result, None
        if application in PANEL_APPS and not self.busy and now >= self.next_read:
            self.busy = True
            self.next_read = now + 600
            threading.Thread(target=self.read, daemon=True).start()
        return result

    def read(self):
        try:
            script = Path(__file__).with_name("read_widgets.ps1").read_text(encoding="utf-8")
            command = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
            done = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                                  capture_output=True, timeout=15, creationflags=0x08000000)
            text = done.stdout.decode("utf-8", "replace")
            kind, temperature = parse(text)
            if kind or temperature is not None:
                self.result = (kind, temperature)
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            self.busy = False
