"""Conversão de unidades do catálogo antes de arredondar a quantidade de pinos."""
from decimal import Decimal
from math import nextafter, inf
import unittest

from calculo import Caso, verifica
from catalogos import BITOLAS, perfil_catalogo
from fases import propriedades
from fechamento import situacao
from propriedades_gerdau import TORSOES


class Catalogo(unittest.TestCase):
    def test_propriedades_em_mm(self):
        self.assertEqual(set(BITOLAS), set(TORSOES))
        for nome, linha in BITOLAS.items():
            with self.subTest(nome=nome):
                p = perfil_catalogo(nome)
                valores = (p.area,p.inercia,*propriedades(p,nome))
                tabela = (*linha[5:],*TORSOES[nome])
                for valor, original, expoente in zip(valores,tabela,(2,4,3,4,4,6),strict=True):
                    self.assertEqual(Decimal(str(valor)),Decimal(str(original))*10**expoente)

    def lote(self, nome, fu, n):
        passo = 3000/n
        c = Caso(perfil_catalogo(nome),6000,345,40,30000,50,110,750,750,140,True,
                 19,fu,95,105,10,1,0,passo,passo/2,0,True,None,55,40,3000,True,
                 largura_por_vao=True,exige_completa=True,fundo_livre=140)
        r = verifica(c)
        self.assertEqual((r["ne"],r["nd"]),(n,n))
        return r["n_integral"], situacao(r["checks"],[],[])

    def test_area_antes_subestimada(self):
        nome = "W 200 × 15,0"
        self.assertEqual(perfil_catalogo(nome).area,1940.)
        fu = 447.08471170740177
        self.assertEqual(self.lote(nome,fu,8),(9,"REPROVADO"))
        self.assertEqual(self.lote(nome,nextafter(fu,inf),8),(8,"ATENDE"))
        self.assertEqual(self.lote(nome,450.,8),(8,"ATENDE"))
        self.assertEqual(self.lote(nome,420.,8),(9,"REPROVADO"))

    def test_area_antes_superestimada(self):
        nome = "W 200 × 26,6"
        self.assertEqual(perfil_catalogo(nome).area,3420.)
        self.assertEqual(self.lote(nome,394.0798232060088,16),(16,"ATENDE"))
        self.assertEqual(self.lote(nome,394.,16),(17,"REPROVADO"))
