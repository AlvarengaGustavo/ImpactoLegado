from legacy_checkout.integration import imported_sale


def handle_sale(payload: dict) -> str:
    return imported_sale(payload['amount'], payload['paid'])
