# GateTT

A small TeamTalk welcome bot. When someone logs into the server, GateTT says
hello with their name and the country their IP address comes from.

That is all it does: no moderation, no word filter, no commands.

## Download

A ready Windows build is on the [releases page](https://github.com/yousef100eg/gatett/releases/latest):

- `GateTT-v1.0.0-win64.zip` - unzip it, edit `config.json`, then run `GateTT.exe`
- `GateTT.exe` - the program on its own; keep `config.json` and `phrases.txt` next to it

The exe is built from this source by GitHub Actions (`.github/workflows/build.yml`).

## What you need

- Windows 10 or 11, with Python 3.9 or newer (or the built `GateTT.exe`)
- A TeamTalk 5 account with **admin** rights. Only admins are shown the IP
  address of other members, and the country comes from that address.
- `wxPython` for the window: `pip install -r requirements.txt`

## Run it

1. Open `config.json` in Notepad and fill in your server and the bot account:

   | Setting | What it is |
   | --- | --- |
   | `server.host` | TeamTalk server address, for example `tt.example.com` |
   | `server.port` | TCP port, usually `10333` |
   | `server.encrypted` | `true` if the server uses an encrypted connection |
   | `account.username` | The bot's account name (must be an admin) |
   | `account.password` | The bot's password |
   | `nickname` | The name the bot shows in the user list |
   | `channel` | Channel the bot sits in, `/` is the root channel |
   | `welcome.mode` | `broadcast`, `channel`, `dm` or `off` |
   | `welcome.delay_seconds` | How long to wait after a login before greeting |
   | `ignore_nicknames` | Names never to greet, for example other bots |

2. Double-click `run.bat`, or run `python app.py`.
3. Press **Start**.

The window has two tabs: **Bot** (Start, Stop, status, log, open the config
file) and **Phrases** (the welcome messages, with Save and Reload).

## Welcome modes

- `broadcast` - everyone on the server sees the message (default)
- `channel` - only the channel the new member is in
- `dm` - a private message to the new member
- `off` - log only, send nothing

## Phrases

`phrases.txt` holds one welcome per line. `{name}` is the member's nickname and
`{country}` is the country found for their IP. Lines that use `{country}` are
skipped when the country cannot be found, so keep a few lines without it.

## Country lookup

The bot asks free services in order and uses the first answer:
`ipwho.is`, `ipapi.co`, `api.country.is`, `ipinfo.io`. Answers are cached in
`geoip_cache.json` for 30 days. If nothing answers, or the address is private,
the country is `unknown`.

## Log

Everything the bot does is written to `gatett.log` next to the program.

## Build GateTT.exe

Run `build_exe.bat`. It installs wxPython and PyInstaller, then writes
`dist\GateTT.exe`. Keep `config.json` and `phrases.txt` next to the exe.

## Credits

The TeamTalk client is a trimmed version of PyTeamTalk by Carter Temm (MIT
License). See `NOTICE.md`.
