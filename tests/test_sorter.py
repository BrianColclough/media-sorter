import tempfile
import unittest
from pathlib import Path
from unittest import mock

from media_sorter import transfer
from media_sorter.config import Config
from media_sorter.sorter import Sorter

MOVIE = "The.Weight.2026.2160p.WEB-DL.mkv"
EPISODE = "Harry.Potter.S01E02.2160p.WEB-DL.mp4"


class SorterTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.down, self.movies, self.tv = root / "Downloads", root / "disk/Movies", root / "disk/TV Shows"
        for d in (self.down, self.movies, self.tv):
            d.mkdir(parents=True)
        self.config = Config(downloads=self.down, movies=self.movies, tv=self.tv,
                             state_dir=root / "state", settle=30, min_movie_size=1000)
        self.now = 1000.0
        self.notes = []
        self.sorter = self.new_sorter()

    def new_sorter(self):
        return Sorter(self.config, notify=lambda title, body: self.notes.append(f"{title}: {body}"),
                      clock=lambda: self.now)

    def download(self, name, size=2000):
        path = self.down / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
        return path

    def settle(self, sorter=None):
        sorter = sorter or self.sorter
        sorter.scan()
        self.now += 31
        sorter.scan()

    def library(self):
        disk = self.movies.parent
        return sorted(str(p.relative_to(disk)) for p in disk.rglob("*") if p.is_file())

    # moving
    def test_files_movie_and_episode(self):
        self.download(MOVIE)
        self.download(EPISODE, size=10)
        self.settle()
        self.assertEqual(self.library(), [f"Movies/The Weight (2026)/{MOVIE}",
                                          f"TV Shows/Harry Potter/Season 1/{EPISODE}"])
        self.assertEqual(list(self.down.iterdir()), [])
        self.assertEqual(len(self.notes), 2)

    def test_other_files_are_ignored_quietly(self):
        self.download("Assignment07_aml.pdf")
        self.download("photo.jpg")
        self.settle()
        self.assertEqual(self.notes, [])
        self.assertEqual(len(list(self.down.iterdir())), 2)

    def test_folder_download_with_obscure_file_name_and_subtitles(self):
        self.download("The.Weight.2026.1080p-GRP/abc.mkv")
        self.download("The.Weight.2026.1080p-GRP/Subs/English.srt", 5)
        self.settle()
        self.assertEqual(self.library(), ["Movies/The Weight (2026)/abc.English.srt",
                                          "Movies/The Weight (2026)/abc.mkv"])
        self.assertFalse((self.down / "The.Weight.2026.1080p-GRP").exists())

    def test_subtitle_beside_video_keeps_its_name(self):
        self.download(MOVIE)
        self.download(MOVIE[:-4] + ".en.srt", 5)
        self.download("Other.Film.2020.srt", 5)
        self.settle()
        self.assertIn(f"Movies/The Weight (2026)/{MOVIE[:-4]}.en.srt", self.library())
        self.assertTrue((self.down / "Other.Film.2020.srt").exists())

    def test_season_arriving_one_episode_at_a_time_shares_a_folder(self):
        names = ["Harry.Potter.S01E01.2160p.AMZN.WEB-DL.DV.HDR[Group].mkv",
                 "Harry.Potter.S01E02.2160p.AMZN.WEB-DL.DV.HDR10+[Group].mp4",
                 "Harry Potter (2026) - S01E03 - 1080p.mkv",
                 "harry.potter.s02e01.mkv"]
        for name in names:
            self.download(name)
            self.settle()
        self.assertEqual(self.library(), sorted(
            [f"TV Shows/Harry Potter/Season 1/{n}" for n in names[:3]]
            + [f"TV Shows/Harry Potter/Season 2/{names[3]}"]))

    def test_show_and_movies_with_similar_names_stay_apart(self):
        movie = "Harry Potter and the Chamber of Secrets 2002 2160p.mkv"
        self.download(movie)
        self.download(EPISODE)
        self.settle()
        self.assertEqual(self.library(), [f"Movies/Harry Potter and the Chamber of Secrets (2002)/{movie}",
                                          f"TV Shows/Harry Potter/Season 1/{EPISODE}"])

    # readiness
    def test_waits_until_file_stops_growing(self):
        path = self.download(MOVIE)
        self.sorter.scan()
        self.now += 31
        path.write_bytes(b"x" * 3000)
        self.sorter.scan()
        self.assertEqual(self.library(), [])
        self.now += 31
        self.sorter.scan()
        self.assertEqual(len(self.library()), 1)

    def test_stalled_download_still_open_for_writing_is_left(self):
        path = self.download(MOVIE)
        with path.open("ab"):
            self.settle()
            self.assertEqual(self.library(), [])
        self.sorter.scan()
        self.assertEqual(len(self.library()), 1)

    def test_browser_partial_beside_file_means_wait(self):
        self.download(MOVIE)
        partial = self.download(MOVIE + ".crdownload")
        self.settle()
        self.assertEqual(self.library(), [])
        partial.unlink()
        self.sorter.scan()
        self.assertEqual(len(self.library()), 1)

    def test_empty_placeholder_is_left(self):
        self.download(EPISODE, 0)
        self.settle()
        self.assertEqual(self.library(), [])

    # leaving things alone
    def test_unclear_and_small_files_flagged_once_even_after_restart(self):
        self.download("Movie.Name.1080p.mkv")
        self.settle()
        self.assertEqual(len(self.notes), 1)
        self.settle(self.new_sorter())
        self.assertEqual(len(self.notes), 1)

    def test_small_movie_is_flagged(self):
        self.download("Beach Trip 2026.mp4", 500)
        self.settle()
        self.assertEqual(self.library(), [])
        self.assertIn("small", self.notes[0])

    def test_many_flags_become_one_notification(self):
        for i in range(10):
            self.download(f"clip{i}/holiday.mp4")
        self.settle()
        self.assertEqual(len(self.notes), 1)

    def test_duplicate_is_left_and_flagged(self):
        folder = self.tv / "Harry Potter" / "Season 1"
        folder.mkdir(parents=True)
        (folder / EPISODE).write_bytes(b"mine")
        self.download(EPISODE)
        self.settle()
        self.assertEqual((folder / EPISODE).read_bytes(), b"mine")
        self.assertTrue((self.down / EPISODE).exists())
        self.assertIn("already in the library", self.notes[0])

    def test_renaming_a_flagged_file_sorts_it(self):
        path = self.download("Movie.Name.mkv")
        self.settle()
        path.rename(self.down / "Movie Name 2019.mkv")
        self.settle()
        self.assertEqual(self.library(), ["Movies/Movie Name (2019)/Movie Name 2019.mkv"])

    def test_nothing_happens_when_drive_is_not_mounted(self):
        self.config.mounts = (self.movies.parent,)  # an ordinary folder, not a mount point
        self.download(MOVIE)
        self.settle()
        self.assertEqual(self.library(), [])
        self.assertTrue((self.down / MOVIE).exists())

    def test_failed_copy_is_flagged_and_not_retried_every_scan(self):
        self.download(MOVIE)
        with mock.patch.object(transfer, "_same_disk", return_value=False), \
                mock.patch.object(transfer, "_checksum", return_value="wrong") as check:
            self.settle()
            self.now += 31
            self.sorter.scan()
            self.assertEqual(check.call_count, 1)
        self.assertTrue((self.down / MOVIE).exists())
        self.assertEqual(len(self.notes), 1)
        self.now += 3601
        self.sorter.scan()
        self.assertEqual(len(self.library()), 1)

    # undo
    def test_undo_puts_everything_back_and_leaves_it_there(self):
        path = self.download(MOVIE)
        sub = self.download(MOVIE[:-4] + ".srt", 5)
        self.settle()
        self.new_sorter().undo()
        self.assertTrue(path.exists() and sub.exists())
        self.assertEqual(self.library(), [])
        self.assertFalse((self.movies / "The Weight (2026)").exists())
        self.settle()
        self.settle(self.new_sorter())
        self.assertEqual(self.library(), [])

    def test_undo_twice_goes_back_two_moves_then_stops(self):
        self.download(MOVIE)
        self.settle()
        self.download(EPISODE)
        self.settle()
        self.assertIn("Harry Potter", self.sorter.undo())
        self.assertIn("The Weight", self.sorter.undo())
        self.assertIsNone(self.sorter.undo())

    def test_check_reports_without_moving(self):
        self.download(MOVIE)
        self.download("Movie.Name.mkv")
        report = dict(self.sorter.check())
        self.assertIn("The Weight (2026)", report[MOVIE])
        self.assertIn("no release year", report["Movie.Name.mkv"])
        self.assertEqual(self.library(), [])
