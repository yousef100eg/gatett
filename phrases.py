"""Welcome phrases, kept in a plain text file the owner can edit."""

import random

FALLBACK = [
    "Welcome {name}!",
    "Hey {name}, welcome in.",
    "{name} is here.",
    "Welcome aboard, {name}.",
]


def _read_text(path):
    """Read the phrase file, coping with a BOM or an Arabic code page."""
    with open(path, "rb") as handle:
        raw = handle.read()
    for encoding in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


class Phrases:
    def __init__(self, path, logger=None):
        self.path = path
        self.log = logger or (lambda message: None)
        self.lines = []
        self._last = None
        self.load()

    def load(self):
        """Load every usable line. Comments, blank lines and a BOM are dropped."""
        try:
            text = _read_text(self.path)
        except OSError as exc:
            self.log("could not read %s: %s" % (self.path, exc))
            text = ""
        lines = []
        for line in text.splitlines():
            line = line.replace("\ufeff", "").strip()
            if not line or line.startswith("#"):
                continue
            lines.append(line)
        self.lines = lines
        self.log("loaded %d welcome phrases from %s" % (len(lines), self.path))
        return lines

    def count(self):
        return len(self.lines)

    def pick(self, name, country, username=""):
        """Pick a random phrase. Lines that need a country are skipped when
        the country is unknown, but every other line stays in play."""
        if country:
            pool = list(self.lines)
        else:
            pool = [line for line in self.lines if "{country}" not in line]
        if not pool:
            pool = list(FALLBACK)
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
