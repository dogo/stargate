import unittest

from inventory import in_stock
from pricing import total


class ShopTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([1.10, 2.20]), 3.3)

    def test_in_stock(self):
        self.assertTrue(in_stock({"apple": 2}, "apple"))


if __name__ == "__main__":
    unittest.main()
