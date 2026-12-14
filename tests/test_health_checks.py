import tempfile
import unittest
from pathlib import Path

from health_checks import inspect_project


class ProjectHealthCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def inspect(self, entry="main.py", size=128, limit=1024):
        return inspect_project(self.root, entry, size, limit)

    def test_valid_entry_point_and_requirements_pass(self):
        (self.root / "main.py").write_text("def main():\n    return 1\n", encoding="utf-8")
        (self.root / "requirements.txt").write_text("aiogram\n", encoding="utf-8")

        checks = self.inspect()
        levels = [level for level, _ in checks]
        messages = [message for _, message in checks]

        self.assertIn("ok", levels)
        self.assertTrue(any("Синтаксис" in message for message in messages))
        self.assertTrue(any("зависимостей найдено" in message for message in messages))

    def test_syntax_error_is_reported_without_execution(self):
        (self.root / "main.py").write_text("def broken(:\n    pass\n", encoding="utf-8")

        checks = self.inspect()

        self.assertTrue(any(level == "error" and "Синтаксическая ошибка" in message
                            for level, message in checks))

    def test_valid_project_code_is_parsed_but_never_executed(self):
        marker = self.root / "should_not_exist.txt"
        (self.root / "main.py").write_text(
            f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n",
            encoding="utf-8",
        )

        self.inspect()

        self.assertFalse(marker.exists())

    def test_symlinked_project_directory_is_rejected(self):
        alias = self.root.parent / f"{self.root.name}-link"
        try:
            alias.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks are not available on this platform")
        self.addCleanup(lambda: alias.unlink(missing_ok=True))

        checks = inspect_project(alias, "main.py", 0, 1024)

        self.assertEqual(checks[0][0], "error")
        self.assertIn("символической ссылкой", checks[0][1])

    def test_path_outside_project_is_rejected(self):
        (self.root / "main.py").write_text("print('safe')\n", encoding="utf-8")

        checks = self.inspect("../outside.py")

        self.assertTrue(any(level == "error" and "за пределы" in message
                            for level, message in checks))

    def test_oversized_project_is_flagged(self):
        (self.root / "main.py").write_text("print('safe')\n", encoding="utf-8")

        checks = self.inspect(size=2048, limit=1024)

        self.assertTrue(any(level == "error" and "превышает" in message
                            for level, message in checks))

    def test_missing_project_returns_one_clear_error(self):
        missing = self.root / "missing"

        checks = inspect_project(missing, "main.py", 0, 1024)

        self.assertEqual(checks, [("error", "Папка проекта не найдена.")])


if __name__ == "__main__":
    unittest.main()
