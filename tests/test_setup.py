import tempfile
import unittest
from pathlib import Path

from media_sorter import config, setup


class SetupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "config.toml"
        for name in ("dl", "Movies", "TV"):
            (self.root / name).mkdir()

    def ask(self, *answers, current=None):
        answers = list(answers)
        self.questions = []

        def reply(question):
            self.questions.append(question)
            return answers.pop(0)

        result = setup.ask_folders(current, reply, print_=lambda *a: None)
        self.assertEqual(answers, [])
        return result

    def test_answers_become_folders(self):
        r = self.root
        self.assertEqual(self.ask(f"{r}/dl", f"{r}/Movies", f"{r}/TV"), (r / "dl", r / "Movies", r / "TV"))

    def test_enter_keeps_the_current_choice(self):
        r = self.root
        current = config.Config(r / "dl", r / "Movies", r / "TV")
        self.assertEqual(self.ask("", "", "", current=current), (r / "dl", r / "Movies", r / "TV"))
        self.assertIn(str(r / "Movies"), self.questions[1])

    def test_pasted_quotes_are_accepted(self):
        r = self.root
        self.assertEqual(self.ask(f"'{r}/dl'", f'"{r}/Movies"', f"{r}/TV/")[0:2], (r / "dl", r / "Movies"))

    def test_missing_folder_is_created_only_if_agreed(self):
        r = self.root
        self.ask(f"{r}/dl", f"{r}/typo", "n", f"{r}/Films", "y", f"{r}/TV")
        self.assertFalse((r / "typo").exists())
        self.assertTrue((r / "Films").is_dir())

    def test_blank_with_no_suggestion_asks_again(self):
        r = self.root
        self.assertEqual(self.ask(f"{r}/dl", "", f"{r}/Movies", f"{r}/TV")[1], r / "Movies")

    def test_service_runs_the_installed_command(self):
        text = setup.service_text(Path("/home/a b/100%/media-sorter"))
        self.assertIn('ExecStart="/home/a b/100%%/media-sorter" watch', text)

    def test_installing_service_replaces_a_link_rather_than_writing_through_it(self):
        target = self.root / "elsewhere.service"
        target.write_text("original")
        unit = self.root / "units" / "media-sorter.service"
        unit.parent.mkdir()
        unit.symlink_to(target)
        setup.write_service(unit, Path("/bin/media-sorter"))
        self.assertEqual(target.read_text(), "original")
        self.assertIn("/bin/media-sorter", unit.read_text())
