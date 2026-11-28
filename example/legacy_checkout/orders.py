from legacy_checkout.pricing import discounted_total


def close_order(subtotal: int, customer_kind: str) -> int:
    # FIXME this hardcoded tax rule breaks newer contracts.
    return discounted_total(subtotal, customer_kind) + 5
