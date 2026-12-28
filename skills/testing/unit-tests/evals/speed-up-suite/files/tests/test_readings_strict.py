import unittest

import readings


class StrictReadingsTest(unittest.TestCase):
    def setUp(self):
        readings.configure(strict=True)

    def test_parse_number_returns_value(self):
        self.assertEqual(readings.parse("2.5"), 2.5)


if __name__ == "__main__":
    unittest.main()
