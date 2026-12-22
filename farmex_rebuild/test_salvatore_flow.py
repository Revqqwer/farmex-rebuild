import pathlib
import tempfile
import unittest

import salvatore_flow as sf


class SalvatoreFlowTests(unittest.TestCase):
    def test_classify_dialog(self):
        self.assertEqual(
            sf.classify_dialog("#32770", r"C:\X\FarmexBot\Loader.exe", ["Tamam"]),
            "salvatore")
        self.assertEqual(
            sf.classify_dialog(
                "#32770", "Knight Online",
                ["Tamam", "Please execute Knight Online via the Launcher!-(NullParam)"]),
            "ko_nullparam")
        self.assertIsNone(sf.classify_dialog("Knight OnLine Client", "Knight OnLine Client", []))
        self.assertIsNone(sf.classify_dialog("#32770", "Baska", ["merhaba"]))

    def test_should_dismiss_only_salvatore(self):
        self.assertTrue(sf.should_dismiss("#32770", r"C:\X\Loader.exe", ["Tamam"]))
        self.assertFalse(sf.should_dismiss(
            "#32770", "Knight Online", ["Please execute Knight Online via the Launcher!-(NullParam)"]))

    def test_next_actions_only_salvatore(self):
        windows = [
            ("#32770", "Knight Online",
             ["Tamam", "Please execute Knight Online via the Launcher!-(NullParam)"]),
            ("#32770", r"C:\X\FarmexBot\Loader.exe", ["Tamam"]),
            ("Knight OnLine Client", "Knight OnLine Client", []),
        ]
        self.assertEqual(sf.next_actions(windows), [1])

    def test_settings_copy_created_and_removed(self):
        with tempfile.TemporaryDirectory() as td:
            src_dir = pathlib.Path(td) / "src"
            dst_dir = pathlib.Path(td) / "dst"
            src_dir.mkdir()
            dst_dir.mkdir()
            src = src_dir / "Settings.ini"
            src.write_text("[BOT]\nID=x\n", encoding="utf-8")
            with sf.settings_ini_copy(src, dst_dir) as created:
                self.assertTrue(created)
                self.assertTrue((dst_dir / "Settings.ini").exists())
            self.assertFalse((dst_dir / "Settings.ini").exists())

    def test_settings_copy_preserves_existing(self):
        with tempfile.TemporaryDirectory() as td:
            src_dir = pathlib.Path(td) / "src"
            dst_dir = pathlib.Path(td) / "dst"
            src_dir.mkdir()
            dst_dir.mkdir()
            src = src_dir / "Settings.ini"
            src.write_text("yeni", encoding="utf-8")
            existing = dst_dir / "Settings.ini"
            existing.write_text("eski", encoding="utf-8")
            with sf.settings_ini_copy(src, dst_dir) as created:
                self.assertFalse(created)
                self.assertEqual(existing.read_text(encoding="utf-8"), "eski")
            self.assertEqual(existing.read_text(encoding="utf-8"), "eski")


if __name__ == "__main__":
    unittest.main()
