import unittest
from legacy_checkout.webhook import handle_sale


class WebhookTests(unittest.TestCase):
    def test_paid_sale(self):
        self.assertEqual(handle_sale({'amount': 100, 'paid': 105}), 'Paid: 105')
