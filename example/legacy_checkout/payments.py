from legacy_checkout.orders import close_order


def charge(subtotal: int, customer_kind: str, paid: int) -> bool:
    return paid >= close_order(subtotal, customer_kind)
