"""A very small window: Start, Stop, status, log, and the phrase list."""

import os
import wx

import config as config_module
from bot import GateTTBot


class GateTTFrame(wx.Frame):
    def __init__(self, config_path):
        self.config_path = os.path.abspath(config_path)
        self.base_dir = os.path.dirname(self.config_path)
        self.config = config_module.load(self.config_path)
        self.bot = None
        super().__init__(None, title="GateTT")
        self.SetSize((820, 620))
        self.SetMinSize((600, 460))
        self._font = wx.Font(int(self.config.get("ui_font_size", 11) or 11),
                             wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL,
                             wx.FONTWEIGHT_NORMAL)
        self._build()
        self._load_phrases()
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self._timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_timer, self._timer)
        self._timer.Start(2000)
        self.Centre()

    # ------------------------------------------------------------------ layout
    def _build(self):
        panel = wx.Panel(self)
        outer = wx.BoxSizer(wx.VERTICAL)
        self.notebook = wx.Notebook(panel)
        self.bot_tab = wx.Panel(self.notebook)
        self.phrases_tab = wx.Panel(self.notebook)
        self.notebook.AddPage(self.bot_tab, "&Bot")
        self.notebook.AddPage(self.phrases_tab, "&Phrases")
        self._build_bot_tab()
        self._build_phrases_tab()
        outer.Add(self.notebook, 1, wx.EXPAND | wx.ALL, 6)
        panel.SetSizer(outer)

    def _build_bot_tab(self):
        sizer = wx.BoxSizer(wx.VERTICAL)

        status_label = wx.StaticText(self.bot_tab, label="&Status")
        status_label.SetFont(self._font)
        self.status_ctrl = wx.TextCtrl(self.bot_tab, value="stopped",
                                       style=wx.TE_READONLY)
        self.status_ctrl.SetName("Status")
        self.status_ctrl.SetFont(self._font)
        self.status_ctrl.SetHelpText("What the bot is doing right now")

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        self.start_btn = wx.Button(self.bot_tab, label="&Start")
        self.start_btn.SetName("Start")
        self.stop_btn = wx.Button(self.bot_tab, label="S&top")
        self.stop_btn.SetName("Stop")
        self.stop_btn.Disable()
        self.config_btn = wx.Button(self.bot_tab, label="Open &config file")
        self.config_btn.SetName("Open config file")
        self.config_btn.SetHelpText("Opens config.json in Notepad so you can change the server and account")
        for button in (self.start_btn, self.stop_btn, self.config_btn):
            button.SetFont(self._font)
            buttons.Add(button, 0, wx.RIGHT, 8)

        log_label = wx.StaticText(self.bot_tab, label="&Log")
        log_label.SetFont(self._font)
        self.log_ctrl = wx.TextCtrl(self.bot_tab,
                                    style=wx.TE_MULTILINE | wx.TE_READONLY)
        self.log_ctrl.SetName("Log")
        self.log_ctrl.SetFont(self._font)
        self.log_ctrl.SetHelpText("Everything the bot has done")

        sizer.Add(status_label, 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        sizer.Add(self.status_ctrl, 0, wx.EXPAND | wx.ALL, 6)
        sizer.Add(buttons, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        sizer.Add(log_label, 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        sizer.Add(self.log_ctrl, 1, wx.EXPAND | wx.ALL, 6)
        self.bot_tab.SetSizer(sizer)

        self.start_btn.Bind(wx.EVT_BUTTON, self.on_start)
        self.stop_btn.Bind(wx.EVT_BUTTON, self.on_stop)
        self.config_btn.Bind(wx.EVT_BUTTON, self.on_open_config)

    def _build_phrases_tab(self):
        sizer = wx.BoxSizer(wx.VERTICAL)
        hint = wx.StaticText(
            self.phrases_tab,
            label="One welcome per line. {name} = nickname, {country} = country.")
        hint.SetFont(self._font)
        self.phrases_ctrl = wx.TextCtrl(self.phrases_tab,
                                        style=wx.TE_MULTILINE | wx.TE_DONTWRAP)
        self.phrases_ctrl.SetName("Welcome phrases")
        self.phrases_ctrl.SetFont(wx.Font(11, wx.FONTFAMILY_TELETYPE,
                                          wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL))
        self.phrases_ctrl.SetHelpText(
            "The list of welcome messages. Save sends them to phrases.txt")

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        self.save_btn = wx.Button(self.phrases_tab, label="&Save phrases")
        self.save_btn.SetName("Save phrases")
        self.reload_btn = wx.Button(self.phrases_tab, label="&Reload from file")
        self.reload_btn.SetName("Reload from file")
        for button in (self.save_btn, self.reload_btn):
            button.SetFont(self._font)
            buttons.Add(button, 0, wx.RIGHT, 8)

        sizer.Add(hint, 0, wx.EXPAND | wx.ALL, 6)
        sizer.Add(self.phrases_ctrl, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 6)
        sizer.Add(buttons, 0, wx.ALL, 6)
        self.phrases_tab.SetSizer(sizer)

        self.save_btn.Bind(wx.EVT_BUTTON, self.on_save_phrases)
        self.reload_btn.Bind(wx.EVT_BUTTON, self.on_reload_phrases)

    # ------------------------------------------------------------------ helpers
    def _phrases_path(self):
        return os.path.join(self.base_dir,
                            self.config.get("phrases_file", "phrases.txt"))

    def _load_phrases(self):
        try:
            with open(self._phrases_path(), "r", encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            text = ""
        self.phrases_ctrl.SetValue(text)

    def _append_log(self, line):
        self.log_ctrl.AppendText(str(line) + "\n")
        self.log_ctrl.ShowPosition(self.log_ctrl.GetLastPosition())

    def _set_status(self, text):
        self.status_ctrl.SetValue(str(text))

    # ------------------------------------------------------------------ actions
    def on_start(self, event=None):
        if self.bot is not None and self.bot.running:
            self._set_status("already running")
            return
        self.config = config_module.load(self.config_path)
        if not str(self.config["server"].get("host") or "").strip():
            message = "no server address yet - press Open config file and fill in server.host"
            self._set_status(message)
            self._append_log(message)
            self.status_ctrl.SetFocus()
            return
        self.bot = GateTTBot(self.config, self.base_dir,
                             log=lambda line: wx.CallAfter(self._append_log, line),
                             status=lambda text: wx.CallAfter(self._set_status, text))
        self._append_log("--- starting ---")
        self.bot.start()
        self._set_status("starting...")
        self.start_btn.Disable()
        self.stop_btn.Enable()
        self.status_ctrl.SetFocus()

    def on_stop(self, event=None):
        if self.bot is not None:
            self._append_log("--- stopping ---")
            self.bot.stop()
            self._set_status("stopped")
        self.start_btn.Enable()
        self.stop_btn.Disable()
        self.status_ctrl.SetFocus()

    def on_open_config(self, event=None):
        try:
            if hasattr(os, "startfile"):
                os.startfile(self.config_path)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", self.config_path])
            self._set_status("config file opened")
        except OSError as exc:
            self._set_status("could not open the config file: %s" % exc)

    def on_save_phrases(self, event=None):
        text = self.phrases_ctrl.GetValue()
        try:
            with open(self._phrases_path(), "w", encoding="utf-8") as handle:
                handle.write(text)
        except OSError as exc:
            self._set_status("could not save the phrases: %s" % exc)
            return
        if self.bot is not None:
            self.bot.phrases.load()
        self._set_status("phrases saved")
        self._append_log("phrases saved to %s" % self._phrases_path())

    def on_reload_phrases(self, event=None):
        self._load_phrases()
        if self.bot is not None:
            self.bot.phrases.load()
        self._set_status("phrases reloaded from the file")

    def on_timer(self, event=None):
        running = self.bot is not None and self.bot.running
        if running:
            if self.start_btn.IsEnabled():
                self.start_btn.Disable()
            if not self.stop_btn.IsEnabled():
                self.stop_btn.Enable()
        else:
            if not self.start_btn.IsEnabled():
                self.start_btn.Enable()
            if self.stop_btn.IsEnabled():
                self.stop_btn.Disable()

    def on_close(self, event):
        if self._timer.IsRunning():
            self._timer.Stop()
        if self.bot is not None:
            self.bot.stop()
        self.Destroy()


def run_gui(config_path):
    app = wx.App(False)
    frame = GateTTFrame(config_path)
    frame.Show()
    app.MainLoop()
    return 0
