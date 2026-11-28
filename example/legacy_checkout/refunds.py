from legacy_checkout.inventory import remaining


def return_to_stock(stock: int, returned: int) -> int:
    return remaining(stock, -returned)
