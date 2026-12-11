import random
from collections import defaultdict


class ActionChoices:
    """Pick each eligible clip once before repeating the group."""
    def __init__(self, catalog):
        self.catalog = catalog
        self.groups = defaultdict(list)
        for action, entry in catalog.items():
            for group in entry.get("groups", ()):
                self.groups[group].append(action)
        self.remaining = {}
        self.last = None

    def choose(self, group, *, avoid=None):
        return self.pick(group, self.groups[group], avoid=avoid)

    def category(self, category, *, avoid=None):
        actions = [action for action, entry in self.catalog.items() if entry["category"] == category and not entry.get("cropped")]
        return self.pick(("category", category), actions, avoid=avoid)

    def pick(self, key, actions, *, avoid=None):
        if not actions:
            return None
        deck = self.remaining.get(key)
        if not deck:
            deck = list(dict.fromkeys(actions))
            random.shuffle(deck)
            self.remaining[key] = deck
        for index in range(len(deck)-1, -1, -1):
            if deck[index] not in (avoid, self.last):
                self.last = deck.pop(index)
                return self.last
        self.last = deck.pop()
        return self.last
