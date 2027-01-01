"""wall_hack_live.py saf kısımlarının testleri (KO gerektirmez)."""
import unittest

import wall_hack_live as wh


class TestConstants(unittest.TestCase):
    def test_address(self):
        self.assertEqual(wh.WALLHACK_MODE_ADDR, 0x561F5C)

    def test_modes(self):
        self.assertEqual(wh.MODE_GENERAL, 0)
        self.assertEqual(wh.MODE_MS_WALLHACK, 1)
        self.assertEqual(wh.MODE_TARGET, 2)


if __name__ == "__main__":
    unittest.main()
