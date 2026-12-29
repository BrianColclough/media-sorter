"""Scan Downloads, move what's finished and recognised, flag the rest, and undo."""
import fcntl
import json
import os
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import transfer
from .library import VIDEO, AlreadyThere, Library, safe_name
from .names import Movie, Unclear, classify

SUBTITLES = {".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt"}
PARTIAL = (".crdownload", ".part", ".partial", ".download", ".!qb", ".aria2")
RETRY_AFTER = 3600


@dataclass
class Config:
    downloads: Path = Path.home() / "Downloads"
    movies: Path = Path("/mnt/storage/Movies")
    tv: Path = Path("/mnt/storage/TV Shows")
    mount: Path | None = Path("/mnt/storage")
    state_dir: Path = Path.home() / ".local/state/media-sorter"
    settle: float = 30
    min_movie_size: int = 300 * 1024 ** 2


class CannotSort(Exception):
    pass


def _signature(path):
    info = path.stat()
    return [info.st_size, info.st_mtime_ns]


def _files_open_for_writing():
    found = set()
    for fd in Path("/proc").glob("[0-9]*/fd/*"):
        try:
            target = os.readlink(fd)
            if target.startswith("/"):
                flags = re.search(r"flags:\s*(\d+)", (fd.parent.parent / "fdinfo" / fd.name).read_text())
                if int(flags[1], 8) & os.O_ACCMODE != os.O_RDONLY:
                    found.add(target)
        except OSError:
            continue  # process ended, or belongs to another user
    return found


class Sorter:
    def __init__(self, config, notify=lambda title, body: None, clock=time.monotonic):
        self.config, self.notify, self.clock = config, notify, clock
        self.library = Library(config.movies, config.tv)
        self.seen = {}
        self.retry_at = {}
        config.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = config.state_dir / "state.json"
        self.history_file = config.state_dir / "history.json"

    # --- saved state
    @contextmanager
    def _lock(self):
        with (self.config.state_dir / "lock").open("w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    @staticmethod
    def _load(path, default):
        return json.loads(path.read_text()) if path.exists() else default

    @staticmethod
    def _save(path, data):
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=1))
        temp.replace(path)

    def history(self):
        return self._load(self.history_file, [])

    def flagged(self):
        return self._load(self.state_file, {}).get("flagged", {})

    # --- looking at Downloads
    def _files(self, suffixes, root=None):
        for folder, dirs, names in os.walk(root or self.config.downloads):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(names):
                path = Path(folder, name)
                if path.suffix.lower() in suffixes and not name.startswith(".") and path.is_file() \
                        and not path.is_symlink():
                    yield path

    def _videos(self):
        for path in self._files(VIDEO):
            size = path.stat().st_size
            is_sample = re.search(r"(^|[-._ ])sample([-._ ]|$)", path.stem, re.I) and size < 300 * 1024 ** 2
            if size and not is_sample:
                yield path

    def _own_folder(self, video):
        """The download folder holding just this one video, if there is one."""
        if video.parent == self.config.downloads:
            return None
        videos = [v for v in self._videos() if video.parent in v.parents]
        return video.parent if videos == [video] else None

    def _is_partial_nearby(self, path):
        if path.parent == self.config.downloads:
            return any(path.with_name(path.name + ext).exists() for ext in PARTIAL)
        top = self.config.downloads / path.relative_to(self.config.downloads).parts[0]
        return any(name.lower().endswith(PARTIAL) for _, _, names in os.walk(top) for name in names)

    def _settled(self, path):
        signature = _signature(path)
        previous, since = self.seen.get(path, (None, None))
        if signature != previous:
            self.seen[path] = (signature, self.clock())
            return False
        return self.clock() - since >= self.config.settle

    def _destination(self, video):
        item = classify(video.name)
        if isinstance(item, Unclear) and (folder := self._own_folder(video)):
            from_folder = classify(folder.name + video.suffix)
            item = from_folder if isinstance(from_folder, Movie) else item
        if isinstance(item, Unclear):
            raise CannotSort(item.reason)
        if isinstance(item, Movie) and video.stat().st_size < self.config.min_movie_size:
            raise CannotSort("too small to be a movie")
        try:
            return self.library.folder_for(item)
        except AlreadyThere as error:
            raise CannotSort(str(error)) from error

    def _subtitles(self, video):
        """Pairs of (subtitle, name it needs so Jellyfin links it to the video)."""
        own = self._own_folder(video)
        for sub in self._files(SUBTITLES, own or video.parent):
            if sub.name.startswith(video.stem + "."):
                yield sub, safe_name(sub.name)
            elif own:
                yield sub, safe_name(f"{video.stem}.{sub.name}")

    def _drive_ready(self):
        c = self.config
        return (c.mount is None or os.path.ismount(c.mount)) and c.movies.is_dir() and c.tv.is_dir()

    # --- commands
    def check(self):
        for video in self._videos():
            name = str(video.relative_to(self.config.downloads))
            try:
                yield name, f"would go to {self._destination(video)}"
            except CannotSort as error:
                yield name, f"stays: {error}"

    def scan(self):
        if not self._drive_ready():
            return
        with self._lock():
            self._scan()

    def _scan(self):
        state = self._load(self.state_file, {})
        old_flags, held = state.get("flagged", {}), state.get("held", {})
        flags, new_flags = {}, []
        videos = list(self._videos())
        self.seen = {p: s for p, s in self.seen.items() if p in videos}
        ready = [v for v in videos if self._settled(v) and held.get(str(v)) != _signature(v)
                 and not self._is_partial_nearby(v)]
        writing = _files_open_for_writing() if ready else set()

        for video in ready:
            key = str(video)
            if str(video.resolve()) in writing:
                continue
            if self.clock() < self.retry_at.get(video, 0):
                if key in old_flags:
                    flags[key] = old_flags[key]
                continue
            try:
                folder = self._destination(video)
                self._move(video, folder)
            except (CannotSort, transfer.TransferError, OSError) as error:
                if not isinstance(error, CannotSort):
                    self.retry_at[video] = self.clock() + RETRY_AFTER
                flags[key] = str(error)
                if old_flags.get(key) != flags[key]:
                    new_flags.append((video.name, flags[key]))

        # Files not looked at this time (still settling, say) keep their old flag.
        for video in videos:
            if str(video) in old_flags and video not in ready and str(video) not in held:
                flags[str(video)] = old_flags[str(video)]
        held = {p: s for p, s in held.items() if Path(p).exists()}
        new_state = {"flagged": flags, "held": held}
        if new_state != state:
            self._save(self.state_file, new_state)
        self._announce_flags(new_flags)

    def _announce_flags(self, items):
        if len(items) > 3:
            self.notify(f"{len(items)} videos left in Downloads", "Run media-sorter status to see why")
        else:
            for name, reason in items:
                self.notify("Left in Downloads", f"{name}\n{reason}")

    def _move(self, video, folder):
        subtitles = list(self._subtitles(video))
        created = [str(p) for p in (folder, folder.parent) if not p.exists()]
        target = folder / safe_name(video.name)
        transfer.move(video, target)
        moves = [[str(video), str(target)]]
        label = folder.name if folder.parent == self.config.movies else f"{folder.parent.name}, {folder.name}"
        entry = {"time": datetime.now().isoformat(timespec="seconds"), "label": label,
                 "moves": moves, "created": created, "undone": False}
        history = self.history() + [entry]
        self._save(self.history_file, history)
        for sub, name in subtitles:
            try:
                transfer.move(sub, folder / name)
            except (transfer.TransferError, OSError):
                continue  # the video matters more; the subtitle stays in Downloads
            moves.append([str(sub), str(folder / name)])
            self._save(self.history_file, history)
        self._remove_empty(video.parent)
        self.notify("Added to Jellyfin", f"{label}\n{video.name}")

    def _remove_empty(self, folder):
        """Remove a download's folder, bottom up, where nothing is left in it."""
        if folder == self.config.downloads:
            return
        for path, _, _ in os.walk(folder, topdown=False):
            try:
                os.rmdir(path)
            except OSError:
                pass

    def undo(self):
        """Reverse the latest move. Returns its label, or None if there isn't one."""
        if not self._drive_ready():
            raise OSError("the storage drive isn't mounted")
        with self._lock():
            history = self.history()
            entry = next((e for e in reversed(history) if not e["undone"]), None)
            if entry is None:
                return None
            state = self._load(self.state_file, {})
            held = state.setdefault("held", {})
            for src, dst in map(lambda pair: map(Path, pair), entry["moves"]):
                if dst.exists():
                    transfer.move(dst, src)
                    held[str(src)] = _signature(src)
                    self._save(self.state_file, state)
            for folder in entry["created"]:
                try:
                    os.rmdir(folder)
                except OSError:
                    pass  # already gone, or something else lives there now
            entry["undone"] = True
            self._save(self.history_file, history)
            return entry["label"]
