"""Minimal TeamTalk 5 TCP client used by GateTT.

Based on PyTeamTalk 0.2 by Carter Temm (MIT License) - see NOTICE.md.
Changed for GateTT:
  * plain-socket transport, so it runs on Python 3.13+ (telnetlib was removed)
  * buffered line reader that never splits a line when a read times out
  * thread-safe sending
  * only the parts GateTT needs (login, events, text messages)
"""

import select
import socket
import ssl
import threading
import time

USER_MSG = 1
CHANNEL_MSG = 2
BROADCAST_MSG = 3

USERTYPE_DEFAULT = 1
USERTYPE_ADMIN = 2

CMD_ERR_IGNORE = -1
CMD_ERR_SUCCESS = 0

SUBSCRIBE_USER_MSG = 0x00000001
SUBSCRIBE_CHANNEL_MSG = 0x00000002
SUBSCRIBE_BROADCAST_MSG = 0x00000004


class TeamTalkError(Exception):
    """Raised when the server answers with an error."""

    def __init__(self, code, message):
        super().__init__("[%s] %s" % (code, message))
        self.code = code
        self.message = message


def _quote(value):
    text = str(value)
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    text = text.replace("\r", " ").replace("\n", " ")
    return '"%s"' % text


def build_message(event, params):
    """Build one protocol line from an event name and ordered params."""
    parts = [event]
    for key, value in params.items():
        if isinstance(value, bool):
            parts.append("%s=%d" % (key, int(value)))
        elif isinstance(value, int):
            parts.append("%s=%d" % (key, value))
        else:
            parts.append("%s=%s" % (key, _quote(value)))
    return " ".join(parts)


def parse_message(line):
    """Parse one protocol line into (event, params)."""
    tokens = []
    buf = []
    in_quotes = False
    escaped = False
    for ch in line.strip():
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == '"':
            in_quotes = not in_quotes
            buf.append(ch)
        elif ch == " " and not in_quotes:
            if buf:
                tokens.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        tokens.append("".join(buf))
    if not tokens:
        return "", {}

    event = tokens[0]
    params = {}
    for token in tokens[1:]:
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
            params[key] = value[1:-1]
        elif value.lstrip("-").isdigit():
            params[key] = int(value)
        elif value.startswith("[") and value.endswith("]"):
            inner = value[1:-1]
            items = []
            if inner:
                for item in inner.split(","):
                    if item.lstrip("-").isdigit():
                        items.append(int(item))
                    else:
                        items.append(item.strip('"'))
            params[key] = items
        else:
            params[key] = value
    return event, params


class TeamTalkClient:
    """A small TeamTalk 5 client: connect, log in, receive events, send text."""

    def __init__(self, host, port=10333, use_ssl=False, logger=None, on_event=None):
        self.host = host
        self.port = int(port)
        self.use_ssl = bool(use_ssl)
        self.log = logger or (lambda msg: None)
        self.on_event = on_event
        self.sock = None
        self._buffer = b""
        self._send_lock = threading.Lock()
        self._subscriptions = {}
        self._stop = False
        self._pinger = None
        self._login_sequence = 0
        self.login_error = None
        self.server_params = {}
        self.me = {}
        self.users = []
        self.channels = []
        self.disconnected = threading.Event()

    # ------------------------------------------------------------------ socket
    def connect(self, timeout=15):
        self._stop = False
        self._buffer = b""
        raw = socket.create_connection((self.host, self.port), timeout=timeout)
        raw.settimeout(None)
        if self.use_ssl:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self.sock = ctx.wrap_socket(raw, server_hostname=self.host)
        else:
            self.sock = raw
        welcome = self.read_line(timeout=timeout)
        if not welcome:
            raise ConnectionError("server did not send a welcome line")
        event, params = parse_message(welcome.decode("utf-8", "replace"))
        if event.lower() != "teamtalk":
            raise ConnectionError("unexpected answer from server: %s" % event)
        self.server_params = params
        return params

    def read_line(self, timeout=1):
        """Return one line without its line break, or b'' on timeout."""
        sock = self.sock
        if self._stop or sock is None:
            return b""
        deadline = time.time() + (timeout if timeout else 1)
        while b"\r\n" not in self._buffer:
            remaining = deadline - time.time()
            if remaining <= 0:
                return b""
            try:
                ready, _, _ = select.select([sock], [], [], remaining)
            except (OSError, ValueError):
                self._stop = True
                return b""
            if not ready:
                return b""
            try:
                chunk = sock.recv(4096)
            except (OSError, socket.timeout):
                self._stop = True
                return b""
            if not chunk:
                self._stop = True
                return b""
            self._buffer += chunk
        line, self._buffer = self._buffer.split(b"\r\n", 1)
        return line

    def send(self, line):
        sock = self.sock
        if self._stop or sock is None:
            return False
        if isinstance(line, str):
            line = line.encode("utf-8")
        line = line.rstrip(b"\r\n") + b"\r\n"
        with self._send_lock:
            try:
                sock.sendall(line)
            except OSError:
                self._stop = True
                return False
        return True

    def disconnect(self):
        self._stop = True
        self.disconnected.set()
        try:
            if self.sock is not None:
                self.sock.close()
        except OSError:
            pass
        self.sock = None

    # ------------------------------------------------------------------ login
    def login(self, nickname, username="", password="", clientname="GateTT",
              protocol="5.6", version="1.0"):
        self.login_error = None
        self._login_sequence = 1
        self.send(build_message("login", {
            "nickname": nickname,
            "username": username,
            "password": password,
            "clientname": clientname,
            "protocol": protocol,
            "version": version,
            "id": 1,
        }))
        self._pinger = threading.Thread(target=self._ping_loop, name="tt-ping")
        self._pinger.daemon = True
        self._pinger.start()
        self.handle_messages()
        if self.login_error:
            raise TeamTalkError(*self.login_error)

    def _ping_loop(self):
        while not self._stop:
            self.send("ping")
            timeout = 30
            try:
                timeout = float(self.server_params.get("usertimeout", 30))
            except (TypeError, ValueError):
                timeout = 30
            if timeout < 1:
                timeout = 0.3
            elif timeout < 1.5:
                timeout = 0.5
            else:
                timeout *= 0.75
            deadline = time.time() + timeout
            while time.time() < deadline and not self._stop:
                time.sleep(0.1)

    # ------------------------------------------------------------------ events
    def subscribe(self, event, func):
        self._subscriptions.setdefault(event.lower(), []).append(func)

    def handle_messages(self, timeout=0.5):
        while not self._stop:
            if self._login_sequence == 2:
                self._login_sequence = 0
                return
            line = self.read_line(timeout)
            if not line:
                continue
            text = line.decode("utf-8", "replace").strip()
            if not text or text == "pong":
                continue
            try:
                event, params = parse_message(text)
            except Exception:
                self.log("could not read a server line: %r" % text[:120])
                continue
            event = event.lower()
            if event == "error":
                code = params.get("number", 0)
                message = params.get("message", "")
                if code in (CMD_ERR_IGNORE, CMD_ERR_SUCCESS):
                    continue
                self.log("server error %s: %s" % (code, message))
                if self._login_sequence == 1:
                    self.login_error = (code, message)
                    self._login_sequence = 2
                continue
            for func in list(self._subscriptions.get(event, [])):
                try:
                    func(self, params)
                except Exception as exc:  # never let one handler stop the loop
                    self.log("handler for %s failed: %s" % (event, exc))
            if self.on_event:
                try:
                    self.on_event(self, event, params)
                except Exception:
                    pass
        self.disconnected.set()

    # ------------------------------------------------------------------ state
    def get_user(self, userid):
        for user in self.users:
            if user.get("userid") == userid:
                return user
        return None

    def get_channel(self, ident):
        for channel in self.channels:
            if isinstance(ident, int) and channel.get("chanid") == ident:
                return channel
            if isinstance(ident, str) and channel.get("channel") == ident:
                return channel
        return None

    # ------------------------------------------------------------------ actions
    def join(self, channel):
        target = channel if isinstance(channel, int) else self.get_channel(channel)
        if isinstance(target, dict):
            target = target.get("chanid")
        if not target:
            return False
        return self.send(build_message("join", {"chanid": target, "password": "", "id": 5}))

    def leave(self):
        return self.send(build_message("leave", {}))

    def broadcast_message(self, text):
        return self.send(build_message("message", {
            "type": BROADCAST_MSG, "content": text}))

    def channel_message(self, text, chanid):
        return self.send(build_message("message", {
            "type": CHANNEL_MSG, "content": text, "chanid": chanid}))

    def user_message(self, text, userid):
        return self.send(build_message("message", {
            "type": USER_MSG, "content": text, "destuserid": userid}))

    def change_status(self, text, mode=0):
        return self.send(build_message("changestatus", {
            "statusmode": mode, "statusmsg": text}))

    # --------------------------------------------------------------- handlers
    def install_default_handlers(self):
        self.subscribe("loggedin", self._on_loggedin)
        self.subscribe("loggedout", self._on_loggedout)
        self.subscribe("adduser", self._on_adduser)
        self.subscribe("removeuser", self._on_removeuser)
        self.subscribe("updateuser", self._on_updateuser)
        self.subscribe("accepted", self._on_accepted)
        self.subscribe("serverupdate", self._on_serverupdate)
        self.subscribe("addchannel", self._on_addchannel)
        self.subscribe("updatechannel", self._on_updatechannel)
        self.subscribe("removechannel", self._on_removechannel)
        self.subscribe("joined", self._on_joined)
        self.subscribe("left", self._on_left)
        self.subscribe("begin", self._on_begin)
        self.subscribe("end", self._on_end)

    def _on_loggedin(self, client, params):
        userid = params.get("userid")
        for user in self.users:
            if user.get("userid") == userid:
                user.update(params)
                return
        self.users.append(dict(params))

    def _on_loggedout(self, client, params):
        userid = params.get("userid")
        if not userid or userid == self.me.get("userid"):
            self._stop = True
            self.disconnected.set()
            return
        self.users = [u for u in self.users if u.get("userid") != userid]

    def _on_adduser(self, client, params):
        user = self.get_user(params.get("userid"))
        if user is not None:
            user.update(params)

    def _on_removeuser(self, client, params):
        user = self.get_user(params.get("userid"))
        if user is not None:
            user.pop("chanid", None)

    def _on_updateuser(self, client, params):
        user = self.get_user(params.get("userid"))
        if user is not None:
            user.update(params)

    def _on_accepted(self, client, params):
        self.me.update(params)

    def _on_serverupdate(self, client, params):
        self.server_params.update(params)

    def _on_addchannel(self, client, params):
        chanid = params.get("chanid")
        for channel in self.channels:
            if channel.get("chanid") == chanid:
                channel.update(params)
                return
        self.channels.append(dict(params))

    def _on_updatechannel(self, client, params):
        channel = self.get_channel(params.get("chanid"))
        if channel is not None:
            channel.update(params)

    def _on_removechannel(self, client, params):
        self.channels = [c for c in self.channels
                         if c.get("chanid") != params.get("chanid")]

    def _on_joined(self, client, params):
        self.me.update(params)

    def _on_left(self, client, params):
        self.me.pop("chanid", None)

    def _on_begin(self, client, params):
        pass

    def _on_end(self, client, params):
        if params.get("id") == 1 and self._login_sequence == 1:
            self._login_sequence = 2
