"""Turn an IP address into a full English country name.

Uses free services that need no API key. The first one that answers wins, and
the answer is cached on disk so a regular visitor costs nothing.
"""

import ipaddress
import json
import os
import threading
import time
import urllib.request

from countries import country_name

USER_AGENT = "GateTT/1.0 (TeamTalk welcome bot)"


def _get_json(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def _from_ipwho(ip, timeout):
    data = _get_json("https://ipwho.is/%s" % ip, timeout)
    if not data.get("success", True):
        return ""
    return (data.get("country") or "").strip() or country_name(data.get("country_code"))


def _from_ipapi(ip, timeout):
    data = _get_json("https://ipapi.co/%s/json/" % ip, timeout)
    if data.get("error"):
        return ""
    return (data.get("country_name") or "").strip() or country_name(data.get("country_code"))


def _from_countryis(ip, timeout):
    data = _get_json("https://api.country.is/%s" % ip, timeout)
    return country_name(data.get("country"))


def _from_ipinfo(ip, timeout):
    data = _get_json("https://ipinfo.io/%s/json" % ip, timeout)
    return country_name(data.get("country"))


PROVIDERS = [
    ("ipwho.is", _from_ipwho),
    ("ipapi.co", _from_ipapi),
    ("api.country.is", _from_countryis),
    ("ipinfo.io", _from_ipinfo),
]


def is_lookup_able(ip):
    """True only for a real, public IP address."""
    if not ip:
        return False
    text = str(ip).strip()
    if text.startswith("::ffff:"):
        text = text[7:]
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return False
    return not (address.is_private or address.is_loopback or address.is_link_local
                or address.is_multicast or address.is_reserved or address.is_unspecified)


class GeoIP:
    """IP -> country name, with a disk cache."""

    def __init__(self, cache_path=None, timeout=3, cache_days=30, logger=None):
        self.cache_path = cache_path
        self.timeout = max(1, int(timeout))
        self.cache_days = max(1, int(cache_days))
        self.log = logger or (lambda message: None)
        self._lock = threading.Lock()
        self._cache = {}
        self._dirty = False
        self._load()

    def _load(self):
        if not self.cache_path or not os.path.exists(self.cache_path):
            return
        try:
            with open(self.cache_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                self._cache = data
        except (OSError, ValueError):
            self._cache = {}

    def save(self):
        if not self.cache_path or not self._dirty:
            return
        with self._lock:
            data = dict(self._cache)
            self._dirty = False
        try:
            folder = os.path.dirname(self.cache_path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(self.cache_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=1, sort_keys=True)
        except OSError as exc:
            self.log("could not save the country cache: %s" % exc)

    def _cached(self, ip):
        entry = self._cache.get(ip)
        if not entry:
            return None
        age_days = (time.time() - float(entry.get("time", 0))) / 86400.0
        if age_days > self.cache_days:
            return None
        return entry.get("country", "")

    def lookup(self, ip):
        """Return a full country name, or '' when it cannot be worked out."""
        if not is_lookup_able(ip):
            return ""
        ip = str(ip).strip()
        cached = self._cached(ip)
        if cached is not None:
            return cached
        for name, provider in PROVIDERS:
            try:
                country = provider(ip, self.timeout)
            except Exception as exc:
                self.log("country lookup on %s failed: %s" % (name, exc))
                continue
            if country:
                with self._lock:
                    self._cache[ip] = {"country": country, "time": time.time()}
                    self._dirty = True
                self.save()
                return country
        self.log("no country found for %s" % ip)
        return ""
