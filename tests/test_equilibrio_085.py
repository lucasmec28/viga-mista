"""A06. Equilíbrio do caso principal sem inferir cortantes de outros casos."""
from dataclasses import replace
import json
import unittest

from calculo import Caso
from catalogos import perfil_catalogo
from equilibrio import conferir_equilibrio


class EquilibrioELU(unittest.TestCase):
    def setUp(self):
        self.c = Caso(perfil_catalogo("W 310 × 38,7"), 6500, 345, 30, 27000, 50, 110,
                      200, 200, 134, True, 19, 450, 95, 105, 10, 1, 0, 80, 40, 0, True,
                      None, 180., 30., 500., True, largura_por_vao=True)
        self.tramo = replace(self.c, largura_por_vao=False, nulo_esq=1000., nulo_dir=5500.,
                             x_max=3250., msd=100., vsd=90.)
        self.apoios = {"esquerdo":{"msd":120.}, "direito":{"msd":80.}}

    def test_reacoes_diferentes(self):
        # Força de 390 kN em x = 500 mm. Reações 360 e 30 kN.
        for x in (500., 6000.):
            c = replace(self.c, x_max=x)
            eq = conferir_equilibrio(c, {}, [(x, 180.)])
            self.assertEqual(eq["v_min_kN"], 360.)
            self.assertIn("360 kN", eq["mensagem"])
            self.assertTrue(eq["exige_justificativa"])
            self.assertEqual(len(eq["pontos"]), 3)
            self.assertEqual(eq, json.loads(json.dumps(eq, allow_nan=False)))
            self.assertEqual(c.vsd, 30.)
            bom = conferir_equilibrio(replace(c, vsd=360.))
            self.assertFalse(bom["exige_justificativa"])
            self.assertEqual(bom["mensagem"], "")

    def test_pico_deslocado(self):
        c = replace(self.c, vao=6000., x_max=700., msd=260., vsd=200.)
        eq = conferir_equilibrio(c)
        self.assertAlmostEqual(eq["v_min_kN"], 260/0.7)
        self.assertTrue(eq["exige_justificativa"])

    def test_continuo_usa_sinais_apoios_e_zeros(self):
        eq = conferir_equilibrio(self.tramo, self.apoios)
        self.assertTrue(eq["exige_justificativa"])
        self.assertEqual(eq["v_min_kN"],120.)
        self.assertEqual([p["m_kNm"] for p in eq["pontos"]],[-120.,0.,100.,0.,-80.])
        self.assertFalse(conferir_equilibrio(replace(self.tramo,vsd=120.), self.apoios)["exige_justificativa"])
        # Ausência de dados de apoio constitui pendência à parte. Não criar M fictício.
        self.assertEqual(len(conferir_equilibrio(self.tramo, {})["pontos"]),3)

    def test_biapoiada_com_inversao(self):
        eq = conferir_equilibrio(replace(self.tramo, largura_por_vao=True))
        self.assertEqual([p["x_mm"] for p in eq["pontos"]], [0.,1000.,3250.,5500.,6500.])
        self.assertFalse(eq["exige_justificativa"])

    def test_secao_intermediaria(self):
        c = replace(self.c,x_max=3250.,msd=120.,vsd=90.)
        self.assertFalse(conferir_equilibrio(c)["exige_justificativa"])
        eq = conferir_equilibrio(c, {}, [(3420.,80.), (1500.,70.)])
        self.assertTrue(eq["exige_justificativa"])
        self.assertAlmostEqual(eq["v_min_kN"],40/.17)
        self.assertEqual(eq["critico"]["inicio_mm"],3250.)
        self.assertEqual(eq["critico"]["fim_mm"],3420.)

    def test_secao_invalida_nao_apaga_outras_checagens(self):
        eq = conferir_equilibrio(self.c, {}, [(-10.,80.),(8500.,80.),(2750.,200.)])
        self.assertTrue(eq["exige_justificativa"])
        self.assertEqual(eq["v_min_kN"],360.)

    def test_m2_ordenado_e_apoio_direito(self):
        apoios = {"esquerdo":{"msd":120.},"direito":{"msd":80.,"aco":
                   {"lb":500.,"m2":-80.,"m_outro":-90.,"mcl":-86.}}}
        eq = conferir_equilibrio(self.tramo,apoios)
        self.assertIn({"x_mm":6000., "m_kNm":-90.},eq["pontos"])
        self.assertIn({"x_mm":6250., "m_kNm":-86.},eq["pontos"])
        self.assertEqual(eq["v_min_kN"],180.)

    def test_mcl_trecho_interno(self):
        intervalo = dict(inicio_mm=400., fim_mm=800., momento_inicio_kNm=-70.,
                         momento_fim_kNm=-35.,mcl=-65.)
        eq = conferir_equilibrio(self.tramo,self.apoios,internos=[intervalo])
        self.assertEqual(eq["v_min_kN"],175.)
        self.assertIn({"x_mm":600.,"m_kNm":-65.},eq["pontos"])

    def test_tolerancia_de_leitura(self):
        # As duas últimas casas arredondadas do V não devem mascarar 0,1 kN.
        c = replace(self.c,msd=260.,x_max=700.,vsd=371.42)
        self.assertFalse(conferir_equilibrio(c)["exige_justificativa"])
        self.assertTrue(conferir_equilibrio(replace(c,vsd=371.33))["exige_justificativa"])
        self.assertTrue(conferir_equilibrio(replace(c,vsd=0.))["exige_justificativa"])

    def test_tolerancia_nao_acumula(self):
        c = replace(self.c,msd=100.04,x_max=1000.,vsd=100.)
        pontos = [(100.*i,10.004*i) for i in range(1,10)]
        eq = conferir_equilibrio(c,{},pontos)
        self.assertTrue(eq["exige_justificativa"])
        self.assertEqual(eq["critico"]["inicio_mm"],0.)
        self.assertEqual(eq["critico"]["fim_mm"],1000.)


if __name__ == "__main__":
    unittest.main()
