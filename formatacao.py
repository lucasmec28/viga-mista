"""Números nas verificações da tela, no JSON e nas memórias."""
from decimal import Decimal
from math import inf


def num(v, casas=2):
    if v == inf:
        return "∞"
    return f"{v:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def decimal_br(v, casas=2):
    """Preserva as casas significativas da entrada, inclusive posições junto a pinos."""
    valor = Decimal(str(v))
    casas = max(casas, -valor.normalize().as_tuple().exponent)
    return num(valor, casas)


def par(a, b, casas=2):
    """Aumenta a precisão só quando o arredondamento ocultaria a diferença."""
    while a != b and casas < 16 and num(a, casas) == num(b, casas):
        casas += 1
    return num(a, casas), num(b, casas)


def razao(indice, casas=2):
    return par(indice, 1., casas)[0]


def percentual(indice, casas=2):
    return par(indice*100, 100., casas)[0]
