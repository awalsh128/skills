import unittest

from cart import total


class TotalTest(unittest.TestCase):
    def test_sums_prices(self):
        self.assertEqual(total([1, 2]), 3)
