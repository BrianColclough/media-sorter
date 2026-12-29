"""Decide which library folder a video belongs in."""
import re
import unicodedata
from pathlib import Path

from .names import Episode, Movie, classify

VIDEO = {".mkv", ".mp4", ".m4v", ".avi", ".mov", ".webm", ".ts", ".m2ts", ".wmv", ".mpg", ".mpeg"}
_PARTS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
          "i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}


class AlreadyThere(Exception):
    pass


def safe_name(name):
    """Drop characters that Windows-formatted (NTFS, exFAT) drives can't store."""
    name = re.sub(r"\s*:\s*", " - ", name)
    return re.sub(r'[<>"/\\|?*\x00-\x1f]', "", name).strip(" .")


def _key(title):
    text = unicodedata.normalize("NFKD", title.lower()).replace("&", " and ")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’`]", "", text)
    words = re.sub(r"[^\w]+|_", " ", text).split()
    return tuple(_PARTS.get(w, w) if i and words[i - 1] == "part" else w for i, w in enumerate(words))


def _split_folder(name):
    """'The Office (US) (2005)' -> (key, 2005)"""
    year = re.search(r"\((\d{4})\)\s*$", name)
    title = name[:year.start()] if year else name
    return _key(re.sub(r"\((US|UK|AU|CA|NZ)\)", "", title)), int(year[1]) if year else None


def videos_in(folder):
    if not folder.is_dir():
        return []
    return [p for p in folder.iterdir() if p.suffix.lower() in VIDEO and p.is_file()]


class Library:
    def __init__(self, movies, tv):
        self.movies, self.tv = Path(movies), Path(tv)

    def folder_for(self, item):
        return self._movie(item) if isinstance(item, Movie) else self._episode(item)

    def _movie(self, movie):
        for folder in self.movies.iterdir():
            if folder.is_dir() and _split_folder(folder.name) == (_key(movie.title), movie.year):
                if videos_in(folder):
                    raise AlreadyThere(f"already in the library as {folder.name}")
                return folder
        return self.movies / safe_name(f"{movie.title} ({movie.year})")

    def _episode(self, ep):
        show = self._show(ep)
        for season in show.iterdir() if show.is_dir() else []:
            number = re.fullmatch(r"(?:season|s)[\s._-]*(\d+)", season.name, re.I)
            is_special = ep.season == 0 and season.name.lower() == "specials"
            if season.is_dir() and (is_special or number and int(number[1]) == ep.season):
                self._check_episode(ep, season)
                return season
        return show / f"Season {ep.season}"

    def _show(self, ep):
        matches = []
        for folder in self.tv.iterdir():
            key, year = _split_folder(folder.name)
            if folder.is_dir() and key == _key(ep.show) and (year is None or ep.year is None or year == ep.year):
                matches.append((year == ep.year, folder))
        if matches:
            return max(matches, key=lambda m: (m[0], m[1].name))[1]
        return self.tv / safe_name(f"{ep.show} ({ep.year})" if ep.year else ep.show)

    @staticmethod
    def _check_episode(ep, season):
        for video in videos_in(season):
            other = classify(video.name)
            if isinstance(other, Episode) and other.season == ep.season and set(other.episodes) & set(ep.episodes):
                raise AlreadyThere(f"already in the library as {season.parent.name}/{season.name}/{video.name}")
