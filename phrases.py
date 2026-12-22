"""Welcome phrases, kept in a plain text file the owner can edit."""

import random


class Phrases:
    def __init__(self, path, logger=None):
        self.path = path
        self.log = logger or (lambda message: None)
        self.lines = []
        self._last = None
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                raw = handle.read()
        except OSError as exc:
            self.log("could not read %s: %s" % (self.path, exc))
            raw = ""
        lines = []
        for line in raw.splitlines():
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            lines.append(text)
        self.lines = lines
        return lines

    def pick(self, name, country, username=""):
        """Pick a phrase that fits what we know about this member."""
        if country:
            pool = [line for line in self.lines if "{country}" in line]
        else:
            pool = [line for line in self.lines if "{country}" not in line]
        if not pool:
            pool = list(self.lines)
        if not pool:
            pool = ["Welcome {name}!"]
        if len(pool) > 1 and self._last in pool:
            pool = [line for line in pool if line != self._last]
        line = random.choice(pool)
        self._last = line
        values = {
            "name": name,
            "country": country or "somewhere",
            "username": username or "",
        }
        try:
            return line.format(**values)
        except (KeyError, IndexError, ValueError):
            return line
