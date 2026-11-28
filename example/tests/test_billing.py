import unittest
from legacy_checkout.billing import settle


class BillingTests(unittest.TestCase):
    def test_regular_sale(self):
        self.assertEqual(settle(100, 'regular', 105), 'Paid: 105')
