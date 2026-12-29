import tempfile
import unittest
from pathlib import Path
from unittest import mock

from media_sorter import config
from media_sorter.config import Config, ConfigError


class ConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "cfg" / "config.toml"

    def write(self, text):
        self.file.parent.mkdir(exist_ok=True)
        self.file.write_text(text)

    def error(self):
        with self.assertRaises(ConfigError) as caught:
            config.load(self.file)
        return str(caught.exception)

    def test_what_is_saved_loads_back_the_same(self):
        original = Config(self.root / 'My "odd" Dløads 🎬', self.root / "Movies", self.root / "TV",
                          mounts=(Path("/mnt/a"), Path("/mnt/b")), settle=45, min_movie_size=100 * 1024 ** 2)
        config.save(original, self.file)
        self.assertEqual(config.load(self.file), original)

    def test_hand_written_file_needs_only_the_three_folders(self):
        self.write('downloads = "~/dl"\nmovies = "/m"\ntv = "/t"\n')
        loaded = config.load(self.file)
        self.assertEqual(loaded.downloads, Path.home() / "dl")
        self.assertEqual((loaded.settle, loaded.min_movie_size, loaded.mounts), (30, 300 * 1024 ** 2, ()))

    def test_problems_are_explained(self):
        self.assertIn("media-sorter setup", self.error())
        self.write("downloads = oops")
        self.assertIn(str(self.file), self.error())
        self.write('downloads = "/d"\nmovies = "/m"\n')
        self.assertIn("tv", self.error())
        self.write('downloads = "/d"\nmovies = "/m"\ntv = "/t"\nmovie = "/x"\n')
        self.assertIn("movie", self.error())
        self.write('downloads = "/d"\nmovies = 5\ntv = "/t"\n')
        self.assertIn("movies", self.error())
        self.write('downloads = "/d"\nmovies = "/m"\ntv = "/t"\nsettle_seconds = "soon"\n')
        self.assertIn("settle_seconds", self.error())
        self.write('downloads = "d"\nmovies = "/m"\ntv = "/t"\n')
        self.assertIn("full path", self.error())

    def test_library_and_downloads_must_not_overlap(self):
        # Otherwise the library itself would be treated as new downloads.
        for down, movies in [("/d", "/d/Movies"), ("/d", "/d"), ("/m/new", "/m")]:
            with self.subTest(down=down, movies=movies):
                self.write(f'downloads = "{down}"\nmovies = "{movies}"\ntv = "/t"\n')
                self.assertIn("inside", self.error())
        self.write('downloads = "/d"\nmovies = "/m"\ntv = "/m"\n')
        self.assertIn("separate", self.error())

    def test_finds_the_drives_the_library_is_on(self):
        with mock.patch("os.path.ismount", lambda p: str(p) in ("/", "/mnt/a", "/mnt/b")):
            self.assertEqual(config.drives_for(Path("/mnt/a/x/Movies"), Path("/mnt/b/TV")),
                             (Path("/mnt/a"), Path("/mnt/b")))
            self.assertEqual(config.drives_for(Path("/srv/Movies"), Path("/srv/TV")), ())
