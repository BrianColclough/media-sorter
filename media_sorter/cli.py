"""Command line: watch, check, status, undo."""
import argparse
import signal
import subprocess
import sys
import time
import traceback

from .sorter import Config, Sorter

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
    flagged = sorter.flagged()
    if flagged:
        print("\nLeft in Downloads:")
        for path, reason in flagged.items():
            print(f"  {path}\n      {reason}")


def main():
    parser = argparse.ArgumentParser(prog="media-sorter", description="Sorts downloaded videos into Jellyfin.")
    parser.add_argument("command", choices=["status", "check", "undo", "watch"], nargs="?", default="status",
                        help="status: recent moves and leftovers (default); check: preview without moving; "
                             "undo: reverse the latest move; watch: run continuously")
    command = parser.parse_args().command
    sorter = Sorter(Config(), notify=notify)
    if command == "watch":
        watch(sorter)
    elif command == "status":
        status(sorter)
    elif command == "check":
        for name, result in sorter.check():
            print(f"{name}\n    {result}")
    else:
        print("Undoing the latest move (waits for any copy in progress)...")
        try:
            label = sorter.undo()
        except Exception as error:
            sys.exit(f"Couldn't undo: {error}")
        print(f"Moved back to Downloads: {label}" if label else "Nothing to undo.")
