from legacy_checkout.billing import settle


def paid_receipt(subtotal: int, customer_kind: str, paid: int) -> str:
    return settle(subtotal, customer_kind, paid)
