import unittest

import ko_launcher


class KoLauncherTests(unittest.TestCase):
    def test_command_line_plain(self):
        self.assertEqual(ko_launcher.build_command_line(r"C:\KO\KnightOnLine.exe"),
                         r'"C:\KO\KnightOnLine.exe"')

    def test_command_line_with_args(self):
        self.assertEqual(
            ko_launcher.build_command_line(r"C:\KO\KnightOnLine.exe", "-a -b"),
            r'"C:\KO\KnightOnLine.exe" -a -b')


if __name__ == "__main__":
    unittest.main()
