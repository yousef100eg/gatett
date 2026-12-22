"""The bot itself: connect, listen for new members, say hello."""

import os
import threading
import time

from geoip import GeoIP
from phrases import Phrases
from tt_client import TeamTalkClient, TeamTalkError

# Login answers that will not get better by trying again.
FATAL_LOGIN_ERRORS = {
    2002,  # invalid account
    2005,  # banned
    2006,  # not authorized
    2012,  # too many logins from this address
}


class GateTTBot:
    """Runs one TeamTalk connection and welcomes everyone who logs in."""

    def __init__(self, config, base_dir, log=None, status=None):
        self.config = config
        self.base_dir = base_dir
        self._log_sink = log
        self._status_sink = status
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread = None
        self._client = None
        self._welcomed = set()
        self._log_lock = threading.Lock()
        self._log_path = os.path.join(base_dir, config.get("log_file", "gatett.log"))
        self.phrases = Phrases(
            os.path.join(base_dir, config.get("phrases_file", "phrases.txt")),
            logger=self.log)
        geo = config.get("geoip", {})
        self.geo = GeoIP(
            cache_path=os.path.join(base_dir, "geoip_cache.json"),
            timeout=geo.get("timeout_seconds", 3),
            cache_days=geo.get("cache_days", 30),
            logger=self.log)

    # ------------------------------------------------------------------ output
    def log(self, message):
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(message)
        with self._log_lock:
            try:
                with open(self._log_path, "a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
            except OSError:
                pass
        if self._log_sink:
            self._log_sink(line)

    def status(self, text):
        if self._status_sink:
            self._status_sink(text)

    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive())

    # ----------------------------------------------------------------- control
    def start(self):
        if self.running:
            return False
        self._stop.clear()
        self._ready.clear()
        self._welcomed.clear()
        self._thread = threading.Thread(target=self._run, name="gatett-bot")
        self._thread.daemon = True
        self._thread.start()
        return True

    def stop(self, wait=5):
        self._stop.set()
        client = self._client
        if client is not None:
            client.disconnect()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(wait)
        self._client = None
        return True

    # -------------------------------------------------------------------- loop
    def _run(self):
        delay = 5
        self.log("starting up")
        while not self._stop.is_set():
            if not str(self.config.get("server", {}).get("host") or "").strip():
                message = ("no server address in config.json (server.host) - "
                           "add it, then press Start again")
                self.log(message)
                self.status(message)
                break
            try:
                self._connect_once()
                delay = 5
            except TeamTalkError as exc:
                self.log("the server refused the login: %s" % exc)
                self.status("login refused: %s" % exc)
                if getattr(exc, "code", 0) in FATAL_LOGIN_ERRORS:
                    self.log("not trying again - check the account in config.json, "
                             "then press Start again")
                    break
            except Exception as exc:
                self.log("connection problem: %s" % exc)
                self.status("not connected: %s" % exc)
            finally:
                self._ready.clear()
                client, self._client = self._client, None
                if client is not None:
                    client.disconnect()
            if self._stop.is_set():
                break
            self.log("trying again in %d seconds" % delay)
            self.status("reconnecting in %d seconds" % delay)
            if self._stop.wait(delay):
                break
            delay = min(delay * 2, 60)
        self.status("stopped")
        self.log("stopped")

    def _connect_once(self):
        server = self.config.get("server", {})
        host = str(server.get("host") or "").strip()
        if not host:
            raise ValueError("no server address in config.json (server.host)")
        port = int(server.get("port") or 10333)
        self.status("connecting to %s:%d" % (host, port))
        self.log("connecting to %s:%d" % (host, port))
        client = TeamTalkClient(host, port, use_ssl=bool(server.get("encrypted")),
                                logger=self.log)
        client.install_default_handlers()
        client.subscribe("loggedin", self._on_loggedin)
        self._client = client
        client.connect()
        name = client.server_params.get("servername", host)
        self.log("connected to %s" % name)

        account = self.config.get("account", {})
        nickname = str(self.config.get("nickname") or "GateTT")
        client.login(nickname, str(account.get("username") or ""),
                     str(account.get("password") or ""), "GateTT")
        role = "admin" if client.me.get("usertype") == 2 else "normal user"
        self.log("signed in as %s (%s)" % (nickname, role))

        channel = str(self.config.get("channel") or "/").strip()
        if channel:
            if client.join(channel):
                time.sleep(1.0)
                self.log("joined channel %s" % channel)

        self._welcomed = {user.get("userid") for user in client.users}
        mode = self.config.get("welcome", {}).get("mode", "broadcast")
        self._ready.set()
        self.status("running - welcoming new members (%s)" % mode)
        self.log("ready - welcome mode: %s" % mode)

        client.handle_messages()
        self.status("connection closed")
        self.log("connection closed by the server")

    # ----------------------------------------------------------------- welcome
    def _on_loggedin(self, client, params):
        if not self._ready.is_set():
            return
        userid = params.get("userid")
        nickname = str(params.get("nickname") or "").strip()
        if userid is None or not nickname:
            return
        if userid == client.me.get("userid"):
            return
        if userid in self._welcomed:
            return
        self._welcomed.add(userid)

        ignore = {str(name).strip().lower()
                  for name in self.config.get("ignore_nicknames", [])}
        if nickname.lower() in ignore:
            self.log("skipping %s (on the ignore list)" % nickname)
            return

        thread = threading.Thread(
            target=self._welcome,
            args=(client, userid, nickname, params.get("username", ""),
                  str(params.get("ipaddr") or "")),
            name="gatett-welcome")
        thread.daemon = True
        thread.start()

    def _welcome(self, client, userid, nickname, username, ip):
        delay = float(self.config.get("welcome", {}).get("delay_seconds", 1.5) or 0)
        if delay > 0:
            time.sleep(delay)
        if self._stop.is_set() or client is not self._client:
            return

        country = self.geo.lookup(ip)
        text = self.phrases.pick(nickname, country, username)
        mode = self.config.get("welcome", {}).get("mode", "broadcast")
        place = "%s (%s)" % (ip or "no ip", country or "unknown")

        if mode == "off":
            self.log("%s joined from %s - mode is off, nothing sent (%r)"
                     % (nickname, place, text))
            return

        sent = False
        if mode == "broadcast":
            sent = client.broadcast_message(text)
        elif mode == "channel":
            user = client.get_user(userid) or {}
            chanid = user.get("chanid") or client.me.get("chanid")
            if chanid:
                sent = client.channel_message(text, chanid)
        elif mode == "dm":
            sent = client.user_message(text, userid)

        if sent:
            self.log("%s joined from %s - sent %s: %s"
                     % (nickname, place, mode, text))
        else:
            self.log("%s joined from %s - sending the %s failed"
                     % (nickname, place, mode))
