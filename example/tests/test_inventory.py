import unittest
from legacy_checkout.inventory import remaining


class InventoryTests(unittest.TestCase):
    def test_remaining(self):
        self.assertEqual(remaining(10, 3), 7)
