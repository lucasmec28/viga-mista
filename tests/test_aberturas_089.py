"""Limites do trapézio em nervura paralela e posição de soldagem no 59S."""
from dataclasses import replace
import unittest

from calculo import Caso, Perfil, verifica
from catalogos import MODOS_BF
from test_deck_083 import POLY
import test_nervura_089 as tela


class CorteParcial(unittest.TestCase):
    def test_limite_estrito_de_bf_nao_confunde_topo_desconhecido_com_cota_real(self):
        c = Caso(Perfil.soldado(350,220,220,12,12,8),6000,345,30,27000,59,120,
                 750,750,202,True,19,450,105,110,10,3,0,250,125,76,False,None,
                 100,80,3000,True,exige_completa=True,fundo_livre=190,passo_nervuras=210,
                 desvio_mesa=0,desvio_stud=0,folga_solda=5,largura_por_vao=True)
        for largura,topo in ((202,"214"),(200,"210")):
            with self.assertRaisesRegex(ValueError, "pelo menos "+topo):
                verifica(replace(c,bf_nervura=largura))
        # bF menor é possível geometricamente, mas não atende ao grupo de três.
        r=verifica(replace(c,bf_nervura=199.999))
        self.assertTrue(any(s==202 and d==199.999 for _,s,d,*_ in r["checks"]))
        # Dimensões compatíveis, parede especial e adoção conservadora de bF.
        for novo in (replace(c,fundo_livre=195), replace(c,paredes_retas=False),
                     replace(c,fundo_livre=205,bf_nervura=202)):
            self.assertTrue(all(s<=d for _,s,d,*_ in verifica(novo)["checks"]))


class Formulario(unittest.TestCase):
    setUp = tela.Formulario.setUp
    rodar = tela.Formulario.rodar
    campo = tela.Formulario.campo

    def test_59s_paralelo_desvio_nulo_e_excessivo(self):
        self.rodar(("Steel deck",POLY),("Nervuras em relação","Paralelas"))
        self.rodar(("Calcular folgas",True))
        centro = "Desvio do grupo em relação ao centro"
        d=self.rodar((centro,0.))
        self.assertEqual(d["folgas_nervura_mm"],{"fundo":19.5,"meia altura":36.5,"topo":53.5})
        self.assertEqual(d["entrada_mm_MPa_kNm_kN"]["largura_mh_real"],92.)
        d=self.rodar((centro,37.))
        self.assertEqual(d["folgas_nervura_mm"]["meia altura"],-.5)
        self.assertTrue(any("Limite o desvio a 36,50 mm" in t.value for t in self.app.error))

    def test_59s_manual_e_corte_completo(self):
        self.rodar(("Steel deck",POLY),("Nervuras em relação","Paralelas"),("Pinos por estação",3))
        self.rodar(("Largura da nervura",MODOS_BF[2]))
        d=self.rodar(("Largura livre no fundo",190.),("Largura bF adotada",202.))
        self.assertNotEqual(d["situacao"],"ATENDE")
        self.assertTrue(any("214" in m for m in d["pendente"]))
        self.assertTrue(any("Reduza a quantidade" in t.value for t in self.app.warning))
        self.rodar(("Largura da nervura",MODOS_BF[1]))
        d=self.rodar(("Largura livre no fundo",190.),("Largura livre no topo",209.))
        self.assertEqual(d["entrada_mm_MPa_kNm_kN"]["bf_nervura"],199.5)
        self.assertTrue(any(t["Resultado"]=="Não atende" and t["Resistente ou disponível"]=="199,50"
                            for t in d["verificações"]))
