"""Números nas verificações da tela, no JSON e nas memórias."""
from decimal import Decimal
from math import inf


def linha_unica(texto):
    """Mantém acentos e símbolos. Separa os trechos de uma colagem por espaços."""
    return "".join(" " if ord(c)<32 or 0xD800<=ord(c)<=0xDFFF
                   or c in "\ufffe\uffff" else c for c in texto)


def num(v, casas=2):
    if v == inf:
        return "∞"
    return f"{v:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def decimal_br(v, casas=2):
    """Preserva as casas significativas da entrada, inclusive posições junto a pinos."""
    valor = Decimal(str(v))
    # Uma cota derivada de outras cotas pode ter mais casas que o seu float.
    # Não expandir, porém, dízimas como as de algumas resistências de cálculo.
    fracao = getattr(v, "fracao", None)
    if fracao is not None and fracao != valor:
        exato = Decimal(fracao.numerator) / Decimal(fracao.denominator)
        if exato == fracao:
            valor = exato
    casas = max(casas, -valor.normalize().as_tuple().exponent)
    return num(valor, casas)


def faixa_tributaria_br(esquerda_m, direita_m):
    """Exibe a soma em metros sem perder, por exemplo, meio milímetro por lado."""
    esq, direita = Decimal(str(esquerda_m)), Decimal(str(direita_m))
    return f"{decimal_br(esq,3)} + {decimal_br(direita,3)} = {decimal_br(esq+direita,3)} m"


def par(a, b, casas=2):
    """Aumenta a precisão só quando o arredondamento ocultaria a diferença."""
    while a != b and casas < 16 and num(a, casas) == num(b, casas):
        casas += 1
    return num(a, casas), num(b, casas)


def razao(indice, casas=2):
    return par(indice, 1., casas)[0]


def percentual(indice, casas=2):
    return par(indice*100, 100., casas)[0]
