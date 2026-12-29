import tempfile
import unittest
from pathlib import Path
from unittest import mock

from media_sorter import transfer


class Transfer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.src, self.dst = self.dir / "a.mkv", self.dir / "lib" / "Movie" / "a.mkv"
        self.src.write_bytes(b"video" * 1000)
        # The test folders share one disk; pretend they don't, so copying is exercised.
        patch = mock.patch.object(transfer, "_same_disk", return_value=False)
        self.same_disk = patch.start()
        self.addCleanup(patch.stop)

    def leftovers(self):
        return [p for p in (self.dir / "lib").rglob("*") if p.is_file()]

    def test_moves_and_removes_original(self):
        mtime = self.src.stat().st_mtime
        transfer.move(self.src, self.dst)
        self.assertEqual(self.dst.read_bytes(), b"video" * 1000)
        self.assertAlmostEqual(self.dst.stat().st_mtime, mtime, places=3)
        self.assertFalse(self.src.exists())
        self.assertEqual(self.leftovers(), [self.dst])

    def test_never_overwrites(self):
        self.dst.parent.mkdir(parents=True)
        self.dst.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            transfer.move(self.src, self.dst)
        self.assertEqual(self.dst.read_bytes(), b"old")
        self.assertTrue(self.src.exists())

    def test_bad_copy_keeps_original_and_cleans_up(self):
        with mock.patch.object(transfer, "_checksum", return_value="wrong"):
            with self.assertRaises(transfer.TransferError):
                transfer.move(self.src, self.dst)
        self.assertTrue(self.src.exists())
        self.assertEqual(self.leftovers(), [])

    def test_interrupted_copy_keeps_original_and_cleans_up(self):
        with mock.patch.object(transfer, "_checksum", side_effect=SystemExit):
            with self.assertRaises(SystemExit):
                transfer.move(self.src, self.dst)
        self.assertTrue(self.src.exists())
        self.assertEqual(self.leftovers(), [])

    def test_source_that_changes_during_copy_is_kept(self):
        real = transfer._checksum

        def grow(path):
            with self.src.open("ab") as f:
                f.write(b"more")
            return real(path)

        with mock.patch.object(transfer, "_checksum", side_effect=grow):
            with self.assertRaises(transfer.TransferError):
                transfer.move(self.src, self.dst)
        self.assertTrue(self.src.exists())
        self.assertEqual(self.leftovers(), [])

    def test_same_disk_renames_instead_of_copying(self):
        self.same_disk.return_value = True
        inode = self.src.stat().st_ino
        transfer.move(self.src, self.dst)
        self.assertEqual(self.dst.stat().st_ino, inode)
        self.assertFalse(self.src.exists())

    def test_same_disk_never_overwrites(self):
        self.same_disk.return_value = True
        self.dst.parent.mkdir(parents=True)
        self.dst.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            transfer.move(self.src, self.dst)
        self.assertEqual(self.dst.read_bytes(), b"old")
