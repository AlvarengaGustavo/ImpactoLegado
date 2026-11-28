from legacy_checkout.billing import settle


def imported_sale(amount: int, paid: int) -> str:
    # This integration still relies on an obsolete gateway protocol, making vendor upgrades difficult.
    return settle(amount, 'regular', paid)
