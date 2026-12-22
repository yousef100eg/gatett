"""GateTT - TeamTalk welcome bot.

Run with no arguments for the window, or with --headless to run without one.
"""

import argparse
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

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

    if not os.path.exists(args.config):
        print("config.json not found: %s" % args.config, file=sys.stderr)
        return 2
    if args.headless:
        return run_headless(args.config)

    from ui import run_gui
    return run_gui(args.config)


if __name__ == "__main__":
    sys.exit(main())
