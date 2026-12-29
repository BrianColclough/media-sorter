"""Work out what a video is from its file name."""
import re
from dataclasses import dataclass
from functools import lru_cache

from guessit import guessit


@dataclass(frozen=True)
class Movie:
    title: str
    year: int


@dataclass(frozen=True)
class Episode:
    show: str
    year: int | None
    season: int
    episodes: tuple[int, ...]


@dataclass(frozen=True)
class Unclear:
    reason: str


def _all(value):
    return value if isinstance(value, list) else [value]


def _clean(raw):
    if " " not in raw.strip():
        raw = re.sub(r"[._]+", " ", raw)
    raw = re.sub(r"\s*-\s+", " - ", raw)
    return re.sub(r"\s+", " ", raw).strip(" -_([")


@lru_cache(maxsize=4096)
def classify(name):
    guess = guessit(name, {"advanced": True})
    title = guess.get("title")
    year = _all(guess["year"])[0] if "year" in guess else None
    if not title:
        return Unclear("can't find a title in the name")
    title = _all(title)[0]

    if guess["type"].value == "episode":
        seasons = _all(guess.get("season", []))
        episodes = _all(guess.get("episode", []))
        if len(seasons) != 1 or not episodes:
            return Unclear("can't tell which season and episode this is")
        return Episode(title.value, year.value if year else None, seasons[0].value,
                       tuple(sorted({e.value for e in episodes})))

    if "date" in guess or not year or year.start < title.end or re.match(r"[-_.]\d\d[-_.]\d\d\b", name[year.end:]):
        return Unclear("no release year in the name")
    # guessit splits "Part II" and subtitles off the title; keep them, or sequels collide.
    end = max(m.end for key in ("title", "alternative_title", "part")
              for m in _all(guess.get(key, [])) if m.start < year.start)
    return Movie(_clean(name[title.start:end]), year.value)
