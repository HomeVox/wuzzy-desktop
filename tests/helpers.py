"""Shared set-up: run the tests from the project folder with fake Windows input."""
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import windows as win  # noqa: E402

DESK = win.Rect(0, 0, 1920, 1040)


def fake_desktop(test, *, idle=0.0, button=False, mouse=(5, 5)):
    """Replace every live desktop query with a fixed, empty desktop."""
    state = {"idle": idle, "button": button, "mouse": mouse}
    stack = ExitStack()
    for name, value in {
        "work_area": lambda point=None: DESK,
        "display_areas": lambda: [DESK],
        "window_platforms": lambda: [],
        "target_window": lambda previous=None: None,
        "idle_seconds": lambda: state["idle"],
        "mouse_position": lambda: state["mouse"],
        "left_button_down": lambda: state["button"],
        "set_cursor": lambda x, y: True,
    }.items():
        stack.enter_context(mock.patch.object(win, name, value))
    test.addCleanup(stack.close)
    return state
