import unittest

from media_sorter.names import Episode, Movie, Unclear, classify


class Movies(unittest.TestCase):
    def check(self, name, title, year):
        self.assertEqual(classify(name), Movie(title, year))

    def test_dotted_release_name(self):
        self.check("The.Weight.2026.2160p.iT.WEB-DL.DV.HDR10+[Ben The Men].mp4", "The Weight", 2026)

    def test_plain_name(self):
        self.check("Elf 2003.mkv", "Elf", 2003)

    def test_keeps_part_number_in_title(self):
        self.check("Back to the Future Part II (1989) DV.mkv", "Back to the Future Part II", 1989)
        self.check("Dune Part Two (2024).mkv", "Dune Part Two", 2024)

    def test_keeps_subtitle_and_part(self):
        self.check("The Hunger Games- Mockingjay - Part 1 (2014).mkv",
                   "The Hunger Games - Mockingjay - Part 1", 2014)

    def test_number_in_title_is_not_the_year(self):
        self.check("Blade.Runner.2049.2017.2160p.mkv", "Blade Runner 2049", 2017)


class Episodes(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(
            classify("Harry.Potter.S01E02.2160p.AMZN.WEB-DL.DV.HDR10+[Ben The Men].mp4"),
            Episode("Harry Potter", None, 1, (2,)))

    def test_double_episode_with_year(self):
        self.assertEqual(
            classify("The Office (US) (2005) - S04E01-E02 - Fun Run (1080p AMZN WEB-DL x265 LION).mkv"),
            Episode("The Office", 2005, 4, (1, 2)))

    def test_special(self):
        self.assertEqual(classify("Doctor.Who.2005.S00E03.mkv"), Episode("Doctor Who", 2005, 0, (3,)))


class UnclearNames(unittest.TestCase):
    def test_left_for_the_user(self):
        for name in ["Movie.Name.1080p.BluRay.mkv", "lecture 5.mp4", "VID_20261010_101010.mp4",
                     "Screen Recording 2026-10-10 at 10.10.10.mp4", "Show.Name.S02.1080p.mkv", "2012.mkv"]:
            with self.subTest(name):
                self.assertIsInstance(classify(name), Unclear)
