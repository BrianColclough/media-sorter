"""The settings file: ~/.config/media-sorter/config.toml"""
import json
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_FILE = Path.home() / ".config/media-sorter/config.toml"
STATE_DIR = Path.home() / ".local/state/media-sorter"
MB = 1024 ** 2

TEMPLATE = """\
# media-sorter settings.
# After editing, run: systemctl --user restart media-sorter

# Where finished downloads appear.
downloads = {downloads}

# Your library: one folder per movie, and one folder per show.
movies = {movies}
tv = {tv}

# Nothing is moved unless these drives are mounted.
require_mounted = {mounts}

# A download is finished once it has been unchanged for this long.
settle_seconds = {settle}

# Smaller videos aren't treated as movies, so personal clips stay put.
min_movie_size_mb = {min_size}
"""


class ConfigError(Exception):
    pass


@dataclass
class Config:
    downloads: Path
    movies: Path
    tv: Path
    mounts: tuple[Path, ...] = ()
    settle: float = 30
    min_movie_size: int = 300 * MB
    state_dir: Path = STATE_DIR


def _path(key, value):
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{key} must be a folder path in quotes")
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ConfigError(f"{key} must be a full path, like /home/you/{value}")
    return path


def _number(key, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ConfigError(f"{key} must be a number")
    return value


def check_folders(downloads, movies, tv):
    """Overlapping folders would make the library look like new downloads."""
    down = downloads.resolve()
    for name, folder in (("movies", movies.resolve()), ("tv", tv.resolve())):
        if folder.is_relative_to(down) or down.is_relative_to(folder):
            raise ConfigError(f"the {name} folder and the downloads folder can't be the same or inside each other")
    if movies.resolve() == tv.resolve():
        raise ConfigError("movies and tv need separate folders")


def load(file=CONFIG_FILE):
    try:
        data = tomllib.loads(file.read_text())
    except FileNotFoundError:
        raise ConfigError("Not set up yet. Run: media-sorter setup") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ConfigError(f"Can't read {file}: {error}") from None
    try:
        missing = [key for key in ("downloads", "movies", "tv") if key not in data]
        if missing:
            raise ConfigError(f"missing setting: {', '.join(missing)}")
        folders = [_path(key, data.pop(key)) for key in ("downloads", "movies", "tv")]
        mounts = data.pop("require_mounted", [])
        if not isinstance(mounts, list):
            raise ConfigError("require_mounted must be a list, like [\"/mnt/media\"]")
        config = Config(*folders, mounts=tuple(_path("require_mounted", m) for m in mounts),
                        settle=_number("settle_seconds", data.pop("settle_seconds", 30)),
                        min_movie_size=int(_number("min_movie_size_mb", data.pop("min_movie_size_mb", 300)) * MB))
        if data:
            raise ConfigError(f"unknown setting: {', '.join(data)}")
        check_folders(*folders)
    except ConfigError as error:
        raise ConfigError(f"Problem in {file}: {error}") from None
    return config


def save(config, file=CONFIG_FILE):
    def quote(value):  # TOML strings and lists of strings are written the same way as JSON
        return json.dumps(value, ensure_ascii=False)

    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(TEMPLATE.format(
        downloads=quote(str(config.downloads)), movies=quote(str(config.movies)), tv=quote(str(config.tv)),
        mounts=quote([str(m) for m in config.mounts]), settle=config.settle,
        min_size=f"{config.min_movie_size / MB:g}"))


def drives_for(*folders):
    """Mount points holding these folders, other than the main disk."""
    found = []
    for folder in folders:
        while not os.path.ismount(folder):
            folder = folder.parent
        if folder != Path("/") and folder not in found:
            found.append(folder)
    return tuple(found)
