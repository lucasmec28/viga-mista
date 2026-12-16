"""Desvios individuais com os fustes exatamente na malha nominal."""
from dataclasses import replace
from unittest import TestCase
from catalogos import MODOS_BF
from calculo import verifica
from test_eixos_0815 import projeto
import test_laje_0812 as tela


class NervurasNaMalha(TestCase):
    def test_passos_dos_centros_independem_da_opcao_de_projeto(self):
        c = replace(projeto("105:0 315:38 525:0"), fundo_livre=145., topo_livre=185.,
                    largura_mh_real=165., bf_nervura=165., passo_nervuras=210.,
                    primeira=105., passo=210., emh=35.)
        for modo in (True, False):
            teste = replace(c, eixos_projeto=modo)
            with self.assertRaisesRegex(ValueError, "172 mm"):
                verifica(teste)
            for d in (25., 24.99, 0.):
                ajuste = replace(teste, desvios_estacoes=(0., d, 0.), desvio_stud=d, emh=73.-d)
                if d == 25.:
                    with self.assertRaisesRegex(ValueError, "185 mm"):
                        verifica(ajuste)
                else:
                    self.assertEqual(verifica(ajuste)["passo_min"], 210.)

    def test_tela_sobreposicao_e_correcao_na_malha(self):
        fluxo = tela.LajeTela()
        self.addCleanup(fluxo.doCleanups)
        fluxo.setUp()
        fluxo.rodar(("Steel deck", "ArcelorMittal Perfilor • Polydeck 59S"),
                    ("Vão da viga", 8400.))
        fluxo.rodar(("Largura da nervura bF", MODOS_BF[1]), ("Primeira estação", 105.))
        def lista(desvio):
            return " ".join(f"{105+210*i}:{desvio if i==1 else 0}" for i in range(40))
        d = fluxo.rodar(("Largura livre no fundo", 145.), ("Largura livre no topo", 185.),
                       ("Posições das estações", lista(38)))
        self.assertNotEqual(d["situacao"],"ATENDE")
        self.assertTrue(any("172 mm" in msg for msg in d["pendente"]), d["pendente"])
        self.assertEqual(d["desvios_estacoes_mm"][1], 38.)
        recuperado = fluxo.rodar(("Posições das estações", lista(0)))
        self.assertFalse(recuperado["entrada_mm_MPa_kNm_kN"]["eixos_projeto"])
        self.assertEqual(len(recuperado["entrada_mm_MPa_kNm_kN"]["estacoes_reais"]), 40)
