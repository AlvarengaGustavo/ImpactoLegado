from legacy_checkout.payments import charge
from legacy_checkout.receipts import receipt


def settle(subtotal: int, customer_kind: str, paid: int) -> str:
    if not charge(subtotal, customer_kind, paid):
        raise ValueError('Pagamento insuficiente')
    return receipt(subtotal, customer_kind)
