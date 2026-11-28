"""Categorias históricas de clientes."""


def kind(customer_id: str) -> str:
    return 'partner' if customer_id.startswith('P-') else 'regular'
