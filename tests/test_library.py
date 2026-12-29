import tempfile
import unittest
from pathlib import Path

from media_sorter.library import AlreadyThere, Library
from media_sorter.names import Episode, Movie


class LibraryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.movies, self.tv = Path(tmp.name, "Movies"), Path(tmp.name, "TV Shows")
        self.movies.mkdir()
        self.tv.mkdir()
        self.lib = Library(self.movies, self.tv)

    def add(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")

    def test_new_movie(self):
        self.assertEqual(self.lib.folder_for(Movie("Elf", 2003)), self.movies / "Elf (2003)")

    def test_reuses_empty_movie_folder_despite_spelling(self):
        (self.movies / "Dune Part 2 (2024)").mkdir()
        self.assertEqual(self.lib.folder_for(Movie("Dune Part Two", 2024)), self.movies / "Dune Part 2 (2024)")

    def test_movie_already_there(self):
        self.add(self.movies / "Schindlers List (1993)" / "a.mkv")
        with self.assertRaises(AlreadyThere):
            self.lib.folder_for(Movie("Schindler's List", 1993))

    def test_same_title_other_year_is_a_different_movie(self):
        self.add(self.movies / "Halloween (1978)" / "a.mkv")
        self.assertEqual(self.lib.folder_for(Movie("Halloween", 2018)), self.movies / "Halloween (2018)")

    def test_sequel_is_not_the_first_film(self):
        self.add(self.movies / "The Godfather (1972)" / "a.mkv")
        self.assertEqual(self.lib.folder_for(Movie("The Godfather Part II", 1974)).name,
                         "The Godfather Part II (1974)")

    def test_characters_the_drive_cannot_store(self):
        self.assertEqual(self.lib.folder_for(Movie("Alien: What If?", 2020)).name, "Alien - What If (2020)")

    def test_new_show(self):
        self.assertEqual(self.lib.folder_for(Episode("Fargo", None, 2, (1,))), self.tv / "Fargo" / "Season 2")

    def test_reuses_odd_season_folder(self):
        (self.tv / "The Office" / "season2").mkdir(parents=True)
        self.assertEqual(self.lib.folder_for(Episode("The Office", 2005, 2, (1,))),
                         self.tv / "The Office" / "season2")

    def test_season_1_is_not_season_10(self):
        (self.tv / "Lost" / "Season 10").mkdir(parents=True)
        self.assertEqual(self.lib.folder_for(Episode("Lost", None, 1, (1,))).name, "Season 1")

    def test_show_with_a_different_year_is_a_different_show(self):
        (self.tv / "Battlestar Galactica (1978)").mkdir()
        self.assertEqual(self.lib.folder_for(Episode("Battlestar Galactica", 2003, 1, (1,))).parent.name,
                         "Battlestar Galactica (2003)")

    def test_episode_already_there_including_inside_a_double(self):
        self.add(self.tv / "The Office" / "season 4" / "The Office - S04E01-E02 - Fun Run.mkv")
        with self.assertRaises(AlreadyThere):
            self.lib.folder_for(Episode("The Office", None, 4, (2,)))
        self.assertEqual(self.lib.folder_for(Episode("The Office", None, 4, (3,))).name, "season 4")
