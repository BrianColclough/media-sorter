"""Command line: setup, status, check, undo, watch."""
import argparse
import signal
import subprocess
import sys
import time
import traceback

from . import config, setup
from .sorter import Sorter

INTERVAL = 20


def notify(title, body):
    print(f"{title}: {body}".replace("\n", " - "), flush=True)
    try:
        subprocess.run(["notify-send", "--app-name=Media Sorter", "--icon=video-x-generic", "--", title, body],
                       timeout=10, check=False, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        pass  # no desktop session yet


def watch(sorter):
    # Turn "stop" into a normal exit so a half-made copy is cleaned up.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"Watching {sorter.config.downloads}", flush=True)
    while True:
        try:
            sorter.scan()
        except Exception:
            traceback.print_exc()
        time.sleep(INTERVAL)


def status(sorter):
    moves = [e for e in sorter.history() if not e["undone"]][-10:]
    print("Recently added:" if moves else "Nothing added yet.")
    for entry in moves:
        print(f"  {entry['time'].replace('T', ' ')}  {entry['label']}")
    if not sorter.library_available():
        print("\nPaused: the library folders aren't available. Is the drive mounted?")
    flagged = sorter.flagged()
    if flagged:
        print("\nLeft in Downloads:")
        for path, reason in flagged.items():
            print(f"  {path}\n      {reason}")


def undo(sorter):
    print("Undoing the latest move (waits for any copy in progress)...")
    try:
        label = sorter.undo()
    except Exception as error:
        sys.exit(f"Couldn't undo: {error}")
    print(f"Moved back to Downloads: {label}" if label else "Nothing to undo.")


def check(sorter):
    for name, result in sorter.check():
        print(f"{name}\n    {result}")


COMMANDS = {
    "status": (status, "recent moves, and videos left in Downloads with the reason (default)"),
    "check": (check, "preview what would happen, without moving anything"),
    "undo": (undo, "put the latest move back in Downloads"),
    "watch": (watch, "sort continuously; the background service runs this"),
}


def main():
    parser = argparse.ArgumentParser(
        prog="media-sorter", description="Files finished video downloads into your media library.")
    commands = parser.add_subparsers(dest="command", metavar="command")
    setup_parser = commands.add_parser("setup", help="choose your folders and start sorting; run again to change them")
    setup_parser.add_argument("--downloads", help="folder where downloads arrive")
    setup_parser.add_argument("--movies", help="folder that holds your movies")
    setup_parser.add_argument("--tv", help="folder that holds your TV shows")
    setup_parser.add_argument("--yes", action="store_true", help="don't ask questions")
    setup_parser.add_argument("--no-service", action="store_true", help="save settings only")
    for name, (_, text) in COMMANDS.items():
        commands.add_parser(name, help=text)
    args = parser.parse_args()
    try:
        if args.command == "setup":
            setup.run(args)
        else:
            COMMANDS[args.command or "status"][0](Sorter(config.load(), notify=notify))
    except config.ConfigError as error:
        print(error, file=sys.stderr)
        sys.exit(2)
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped.")
