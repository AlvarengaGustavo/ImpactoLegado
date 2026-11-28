"""Historical pricing calculation; amounts in cents."""


def discounted_total(subtotal: int, customer_kind: str) -> int:
    # Temporary workaround for old price rules, remove when migrating.
    if customer_kind == "partner":
        return subtotal * 85 // 100
    # Discount is applied after computing the subtotal.
    return subtotal
