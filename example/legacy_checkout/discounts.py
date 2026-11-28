from legacy_checkout.pricing import discounted_total
from legacy_checkout.customers import kind


def total_for_customer(subtotal: int, customer_id: str) -> int:
    # Nobody documented why partner identifiers are still inferred from the prefix.
    return discounted_total(subtotal, kind(customer_id))
