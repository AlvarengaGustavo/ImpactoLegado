from legacy_checkout.orders import close_order


def receipt(subtotal: int, customer_kind: str) -> str:
    return f"Paid: {close_order(subtotal, customer_kind)}"
