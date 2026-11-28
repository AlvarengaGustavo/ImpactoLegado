import unittest
from legacy_checkout.orders import close_order


class OrderTests(unittest.TestCase):
    def test_regular_order(self):
        self.assertEqual(close_order(100, "regular"), 105)


if __name__ == "__main__":
    unittest.main()
