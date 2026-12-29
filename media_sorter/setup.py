"""Guided setup: choose folders, preview, and install the background service."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import config as cfg
from .sorter import Sorter

SERVICE_FILE = Path.home() / ".config/systemd/user/media-sorter.service"
SERVICE = """\
[Unit]
Description=Sort downloaded videos into the media library

[Service]
ExecStart="{command}" watch
Restart=on-failure
RestartSec=30
# Exit status 2 means the settings need fixing; restarting wouldn't help.
RestartPreventExitStatus=2
# Stay out of the way of video playback.
Nice=10
IOSchedulingClass=idle

[Install]
WantedBy=default.target
"""


def _default_downloads():
    try:
        out = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True).stdout.strip()
        if out and Path(out) != Path.home():
            return Path(out)
    except OSError:
        pass
    return Path.home() / "Downloads"


def _yes(answer):
    return answer.strip().lower() in ("", "y", "yes")


def _folder(text):
    return Path(os.path.abspath(Path(text.strip().strip("'\"")).expanduser()))


def ask_folders(current, ask=input, print_=print):
    questions = [
        ("Where do your downloads arrive?", current.downloads if current else _default_downloads()),
        ("Which folder holds your movies?", current.movies if current else None),
        ("Which folder holds your TV shows?", current.tv if current else None),
    ]
    chosen = []
    for question, suggestion in questions:
        while True:
            answer = ask(f"{question}{f' [{suggestion}]' if suggestion else ''}\n> ")
            if not answer.strip():
                if not suggestion:
                    print_("Please type the folder's path.")
                    continue
                folder = suggestion
            else:
                folder = _folder(answer)
            if not folder.is_dir():
                if not _yes(ask(f"{folder} doesn't exist. Create it? [Y/n] ")):
                    continue
                try:
                    folder.mkdir(parents=True)
                except OSError as error:
                    print_(f"Couldn't create it: {error.strerror}")
                    continue
            chosen.append(folder)
            break
    return tuple(chosen)


def service_text(command):
    return SERVICE.format(command=str(command).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%"))


def write_service(unit, command):
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.unlink(missing_ok=True)
    unit.write_text(service_text(command))


def _start_service():
    command = shutil.which(sys.argv[0]) or sys.argv[0]
    write_service(SERVICE_FILE, Path(os.path.abspath(command)))
    for args in (["daemon-reload"], ["enable", "media-sorter"], ["restart", "media-sorter"]):
        result = subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)
        if result.returncode:
            raise cfg.ConfigError(f"Settings are saved, but the service didn't start: {result.stderr.strip()}")


def run(args):
    """args: downloads, movies, tv (or None), yes, no_service"""
    try:
        current = cfg.load()
    except cfg.ConfigError as error:
        current = None
        if cfg.CONFIG_FILE.exists():
            print(f"{error}\nStarting again with new settings.\n")

    given = (args.downloads, args.movies, args.tv)
    if any(given) or args.yes:
        old = (current.downloads, current.movies, current.tv) if current else (_default_downloads(), None, None)
        folders = tuple(_folder(new) if new else before for new, before in zip(given, old))
        if None in folders:
            raise cfg.ConfigError("Give both --movies and --tv, or run media-sorter setup on its own to be asked.")
        for folder in folders:
            if not folder.is_dir():
                raise cfg.ConfigError(f"{folder} doesn't exist")
    else:
        folders = ask_folders(current)
    cfg.check_folders(*folders)

    new = cfg.Config(*folders, mounts=cfg.drives_for(*folders[1:]))
    if current:
        new.settle, new.min_movie_size = current.settle, current.min_movie_size
    cfg.save(new)
    print(f"\nSaved {cfg.CONFIG_FILE}")
    if new.mounts:
        print(f"Nothing will be moved unless {' and '.join(map(str, new.mounts))} is mounted.")

    report = list(Sorter(new).check())
    if report:
        print(f"\nVideos already in {new.downloads}:")
        for name, result in report[:15]:
            print(f"  {name}\n      {result}")
        if len(report) > 15:
            print(f"  ...and {len(report) - 15} more (see them all with: media-sorter check)")

    if args.no_service or not shutil.which("systemctl"):
        print("\nTo sort automatically, keep this running: media-sorter watch")
        return
    if args.yes or _yes(input("\nStart sorting automatically, now and whenever you log in? [Y/n] ")):
        _start_service()
        print("Running. Check on it any time with: media-sorter")
    else:
        print("Not started. Run media-sorter setup again when you're ready.")
