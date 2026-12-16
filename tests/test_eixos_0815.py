"""Posições dos pinos e centros das nervuras em uma lista de projeto."""
from dataclasses import replace
from math import nextafter
from unittest import TestCase

from calculo import verifica
from medidas import estacoes_com_desvios
from test_calculo import referencia


def projeto(texto):
    c = referencia()
    posicoes, desvios = estacoes_com_desvios(texto, c.vao)
    maior = max(desvios)
    return replace(c, fundo_livre=140., topo_livre=220., largura_mh_real=180.,
                   bf_nervura=180., passo_nervuras=305., passo=305., primeira=152.5,
                   x_max=1525., eixos_projeto=True, estacoes_reais=posicoes,
                   desvios_estacoes=desvios, desvio_stud=maior, emh=80.5-maior)


class EixosProjeto(TestCase):
    def test_pinos_a_215_mm_em_nervuras_a_305_mm(self):
        c = projeto("1417,5:45 1632,5:45")
        r = verifica(c)
        self.assertEqual(r["posicoes"], [1417.5, 1632.5])
        self.assertEqual((r["ne"], r["nd"]), (1, 1))
        self.assertEqual((r["passo_min"], r["passo_max"], r["passo_fix_forma"]), (215, 215, 215))
        self.assertEqual((r["rp"], r["rp_max"], r["emh_max"]), (.60, .75, 125.5))
        with self.assertRaisesRegex(ValueError, "malha"):
            verifica(replace(c, eixos_projeto=False))
        # A lista simples tem um deslocamento comum, sem alternância de sinais.
        with self.assertRaisesRegex(ValueError, "passo"):
            verifica(replace(c, desvios_estacoes=None))

    def test_um_unico_centro_por_estacao_intermediaria(self):
        # Cada par admite 245 mm, mas isso exigiria simultaneamente os centros
        # 1245 e 1155 para a segunda nervura.
        for trecho in ("1000:0 1200:45", "1200:45 1400:0"):
            verifica(projeto(trecho))
        with self.assertRaisesRegex(ValueError, "passo"):
            verifica(projeto("1000:0 1200:45 1400:0"))
        c = projeto("1500:5 1000:0 1200:45")
        self.assertEqual(verifica(c)["posicoes"], [1000, 1200, 1500])
        self.assertEqual(verifica(replace(c, desvio_stud=None)), verifica(c))

    def test_passo_nominal_e_limites_do_corte(self):
        c = projeto("1000:10 1200:10")
        # Os centros mais distantes ficam a exatamente 220 mm. O topo não cabe.
        for topo in (220., None):
            with self.assertRaisesRegex(ValueError, "passo"):
                verifica(replace(c, topo_livre=topo))
        verifica(replace(c, estacoes_reais=(1000., nextafter(1200., 1201.))))
        c = projeto("1000:10 1400:10")
        for passo in (None, 0., 220.):
            with self.subTest(passo=passo), self.assertRaisesRegex(ValueError, "passo"):
                verifica(replace(c, passo_nervuras=passo))

    def test_dados_da_lista_devem_corresponder_ao_corte(self):
        c = projeto("1417,5:45 1632,5:45")
        for desvios in ((), (45,), (45, 45, 45), (45, -1), (45, float("nan")), (0, 0)):
            with self.subTest(desvios=desvios), self.assertRaisesRegex(ValueError, "desvio"):
                verifica(replace(c, desvios_estacoes=desvios))
