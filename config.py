"""Settings for GateTT, read from config.json next to the program."""

import copy
import json
import os

DEFAULTS = {
    "server": {"host": "", "port": 10333, "encrypted": False},
    "account": {"username": "", "password": ""},
    "nickname": "GateTT",
    "channel": "/",
    "welcome": {"mode": "broadcast", "delay_seconds": 1.5},
    "geoip": {"timeout_seconds": 3, "cache_days": 30},
    "ignore_nicknames": [],
    "log_file": "gatett.log",
    "phrases_file": "phrases.txt",
    "ui_font_size": 11,
}

MODES = ("broadcast", "channel", "dm", "off")


def _merge(base, extra):
    result = copy.deepcopy(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load(path):
    """Load config.json, filling in anything missing with the defaults."""
    data = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    config = _merge(DEFAULTS, data)
    mode = str(config["welcome"].get("mode", "broadcast")).lower()
    config["welcome"]["mode"] = mode if mode in MODES else "broadcast"
    return config


def save(path, config):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
