"""GateTT - TeamTalk welcome bot.

Run with no arguments for the window, or with --headless to run without one.
"""

import argparse
import os
import shutil
import sys
import time


def _base_dir():
    """Folder the program runs from: next to the exe when frozen."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def _copy_bundled_files():
    """A frozen exe carries a copy of config.json and phrases.txt; put them
    next to the exe the first time so the owner can edit them."""
    bundle = getattr(sys, "_MEIPASS", None)
    if not bundle:
        return
    for name in ("config.json", "phrases.txt"):
        target = os.path.join(BASE_DIR, name)
        source = os.path.join(bundle, name)
        if not os.path.exists(target) and os.path.exists(source):
            try:
                shutil.copyfile(source, target)
            except OSError:
                pass


import config as config_module  # noqa: E402
from bot import GateTTBot  # noqa: E402


def run_headless(config_path):
    settings = config_module.load(config_path)
    bot = GateTTBot(settings, os.path.dirname(config_path),
                    log=lambda line: print(line, flush=True),
                    status=lambda text: print("[status] " + text, flush=True))
    bot.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nstopping...")
        bot.stop()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="GateTT - TeamTalk welcome bot")
    parser.add_argument("--config", default=os.path.join(BASE_DIR, "config.json"),
                        help="path to config.json")
    parser.add_argument("--headless", action="store_true",
                        help="run without a window (console log only)")
    args = parser.parse_args(argv)

    _copy_bundled_files()
    if not os.path.exists(args.config):
        print("config.json not found: %s" % args.config, file=sys.stderr)
        return 2
    if args.headless:
        return run_headless(args.config)

    from ui import run_gui
    return run_gui(args.config)


if __name__ == "__main__":
    sys.exit(main())
