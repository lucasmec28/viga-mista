"""Contagem inteira a partir das entradas, antes de arredondar as forças."""
from decimal import Decimal, localcontext
from math import ceil
from unittest import TestCase

from calculo import Caso, Perfil, verifica
from fases import DIST_MCR
from fechamento import situacao
from interface_fases import resultados_apoio
from memoria import forcas_contagem
from test_memorias_082 import blocos
from test_precisao_088 import numero, teto_word


PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459")


def exigidos(forca, diametro):
    # Nos casos abaixo governa o aço do conector. Forças em N.
    q = PI * diametro**2 * 450 * Decimal("0.75") / (4 * Decimal("1.25"))
    return ceil(forca / q)


class ContagemDePinos(TestCase):
    def setUp(self):
        self.perfil = Perfil.soldado(420, 180, 180, 14, 14, 9)
        self.enterContext(localcontext()).prec = 55

    def test_apoio_negativo(self):
        for diametro, area, n, esperado in (
            (19, 880.3567283430168, 5, 6),
            (19, 1056.42807401162, 6, 6),
            (16, 874.0162089699093, 7, 8),
        ):
            with self.subTest(diametro=diametro, area=area):
                ts = Decimal(str(area)) * 500 / Decimal("1.15")
                self.assertEqual(exigidos(ts, diametro), esperado)
                c = Caso(self.perfil, 12600, 345, 35, 31500, 55, 145, 1200, 1200, 165,
                         True, diametro, 450, 118, 120, 16, 1, 63, 125, 62.5, 0, True,
                         None, 220, 245, 6300, False, 125*n, 12600-125*n, exige_completa=True)
                apoio = dict(msd=105, titulo="M-", mista=dict(
                    area=area, fys=500, cobr_eixo=32, metodo=DIST_MCR, mcr=750))
                checks, r = resultados_apoio(c, verifica(c), "soldado", "esquerdo", apoio)
                self.assertEqual((r["pinos"], r["exigidos"]), (n, esperado))
                base = verifica(c)
                meta = {"resistências_por_trecho":[dict(r, titulo="Apoio esquerdo", mesa="inferior")]}
                itens = blocos(c, base, base["checks"], meta)
                self.assertEqual(teto_word(itens, "req"), (esperado, esperado))
                self.assertEqual(situacao(checks, [], []), "ATENDE" if n >= esperado else "REPROVADO")

    def test_interacao_completa_nos_dois_lados_do_pico(self):
        for diametro, esquerda, direita, esperado in (
            (16, 231.24512695255376, 450, 17),
            (19, 480.3310367770935, 480.3310367770935, 16),
        ):
            with self.subTest(diametro=diametro):
                # Capa de 70 mm. O concreto limita Fhd em ambos os casos.
                largura = Decimal(str(esquerda)) + Decimal(str(direita))
                fhd = largura * 70 * 30 * Decimal("0.85") / Decimal("1.4")
                self.assertEqual(exigidos(fhd, diametro), esperado)
                c = Caso(self.perfil, 8000, 345, 30, 27000, 50, 120, esquerda, direita,
                         150, True, diametro, 450, 95, 105, 15, 1, 0, 250, 125, 0, True,
                         None, 100, 100, 4000, True, exige_completa=True)
                r = verifica(c)
                self.assertEqual(r["n_integral"], esperado)
                a,b = map(numero, forcas_contagem(r["fhd"],r["q"]))
                self.assertEqual(ceil(a/b), esperado)
                itens = blocos(c, r, r["checks"], dict(interacao_trechos=r["interacao_trechos"]))
                self.assertEqual(teto_word(itens, "int"), (esperado, esperado))
                atende = 16 >= esperado
                trechos = [(t["n"], t["minimo_pinos"], t["atende"]) for t in r["interacao_trechos"]]
                self.assertEqual(trechos, [(16, esperado, atende)] * 2)
                self.assertEqual(r["eta"] == 1, atende)
                self.assertEqual(situacao(r["checks"], [], []), "ATENDE" if atende else "REPROVADO")
