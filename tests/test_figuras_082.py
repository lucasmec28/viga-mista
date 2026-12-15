"""A08 · representação dos pinos na nervura paralela e no corte longitudinal."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from matplotlib.patches import Rectangle

from figuras import detalhe_deck, secao
from test_calculo import referencia


def desenho(c):
    with patch("figuras.png", side_effect=lambda fig: fig):
        fig = detalhe_deck(c, 274)
    eixos = [p.get_x()+p.get_width()/2 for p in fig.axes[0].patches
             if isinstance(p, Rectangle) and p.get_height() == c.altura_pino
             and p.get_width() == c.diametro]
    textos = [t.get_text() for ax in fig.axes for t in ax.texts]
    return eixos, textos


class DetalheNervura(unittest.TestCase):
    def test_eixos_e_ocupacao(self):
        for num, esperado, ocupacao in [(1, [0], "19,0"), (2, [-40, 40], "99,0"),
                                         (3, [-80, 0, 80], "179,0")]:
            with self.subTest(pinos=num):
                c = replace(referencia(), paralelo=True, pinos_linha=num, afast_transv=80,
                            fundo_livre=118, topo_livre=156)
                eixos, textos = desenho(c)
                self.assertEqual(eixos, esperado)
                self.assertIn(ocupacao+" mm", textos)
                self.assertIn("Fundo livre 118,0", textos)
                self.assertIn("156,0 mm", textos)

    def test_abertura_insuficiente_mesmo_com_bf_e_mesa_maiores(self):
        c = replace(referencia(), paralelo=True, pinos_linha=2, afast_transv=130,
                    bf_nervura=160, fundo_livre=120, topo_livre=200)
        self.assertIn("Não cabe · fundo", desenho(c)[1])
        self.assertIn("Não cabe · topo", desenho(replace(c, fundo_livre=200, topo_livre=120))[1])

    def test_fundo_desconhecido_nao_assume_bf(self):
        c = replace(referencia(), paralelo=True, pinos_linha=2, afast_transv=80)
        textos = desenho(c)[1]
        self.assertIn("Fundo livre a confirmar", textos)
        self.assertIn("Conferir encaixe e solda", textos)

    def test_corte_perpendicular_a_nervuras_transversais_sobrepoe_pinos(self):
        c = replace(referencia(), pinos_linha=3, afast_transv=80)
        eixos, textos = desenho(c)
        self.assertEqual(eixos, [0])
        self.assertIn("eₘₕ 59,0", textos)

    def test_renderiza_detalhe_e_secao(self):
        c = replace(referencia(), paralelo=True, pinos_linha=2, afast_transv=80,
                    fundo_livre=118, topo_livre=156)
        for imagem in (secao(c), detalhe_deck(c, 274)):
            self.assertTrue(imagem.startswith(b"\x89PNG\r\n\x1a\n"))
