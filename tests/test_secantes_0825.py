"""O mesmo trecho nas duas origens de coordenada e nos dois modos de leitura."""
import unittest

from calculo import Caso, Perfil, cortante_aco
from cortantes import cortes_lote, corte_principal, secante_diagrama
from equilibrio import conferir_equilibrio
from fechamento import situacao
from interacao import MODELO_CORTE, MODELO_CRITICAS, leituras_lote, ler_lote


class Secantes(unittest.TestCase):
    def setUp(self):
        p = Perfil.soldado(500,200,200,12,12,8)
        self.vrd = cortante_aco(p,275)
        self.assertAlmostEqual(self.vrd,600.)
        self.c = Caso(p,9000,275,30,30000,50,110,1000,1000,140,True,19,450,95,
                      105,10,1,0,100,50,0,True,None,400,600,4500,True,largura_por_vao=True)

    def test_igualdade_no_caso_principal_e_no_lote(self):
        r,v,b = ler_lote(MODELO_CORTE+"ELU;0;4500;9000;400;600",9000)
        for x in (.3, 8999.7):
            for m,esperado in ((.17999,"ATENDE"),(.18,"ATENDE"),(.18001,"REPROVADO")):
                csv = MODELO_CRITICAS + f"ELU;4500;{x};{m}".replace(".",",")
                linhas,checks,avisos = cortes_lote(r,v,b,leituras_lote(r,csv),self.vrd)
                self.assertEqual(situacao(checks,avisos,[]),esperado)
                eq = conferir_equilibrio(self.c,criticas=[(x,m)])
                adicionais = corte_principal(eq,self.vrd)
                self.assertEqual(bool(adicionais),esperado=="REPROVADO")
                self.assertEqual(eq["v_min_kN"],linhas[0]["secante"]["minimo_kN"])
                if m == .18:
                    self.assertEqual(eq["v_min_kN"],600.)
                    self.assertFalse(avisos)
                    self.assertFalse(linhas[0]["excede_vrd"])

    def test_subtrair_duas_ordenadas_sem_arredondar(self):
        for a,b in ((0.,.3),(8100.,8100.3),(8999.7,9000.)):
            for ma,mb in ((399.82,400.),(-400.,-399.82),(0.09,-0.09)):
                self.assertEqual(secante_diagrama(a,ma,b,mb),(.3,.18,600.))
