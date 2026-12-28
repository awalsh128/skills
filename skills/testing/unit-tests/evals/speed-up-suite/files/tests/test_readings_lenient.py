import unittest

import readings


class LenientReadingsTest(unittest.TestCase):
    def setUp(self):
        readings.configure(strict=False)

    def test_parse_bad_text_returns_none(self):
        self.assertIsNone(readings.parse("n/a"))


if __name__ == "__main__":
    unittest.main()
