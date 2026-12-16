"""A estabilidade pendente não elimina a reprovação por limite da seção de aço."""
from unittest import TestCase
from unittest.mock import patch
from calculo import Perfil
from fases import CENTRO, CONTINUA, CRITICO, EXTERNO, TOPO, UNIFORME
from fechamento import situacao
from interface_fases import ACO, apoio, concretagem


class Formulario:
    def __init__(self, metodo, m):
        self.valores = {"obra/positivo/n":1,"obra/negativo/n":1,"obra/vsd":249.6,
                        "obra/positivo/0/msd/":m,"obra/negativo/0/msd/":0.,
                        "obra/positivo/0/estabilidade":metodo,"obra/positivo/0/lb":9600.,
                        "obra/positivo/0/diagrama":UNIFORME,"final/esquerdo/msd/":m,
                        "final/esquerdo/sec":ACO,"final/esquerdo/estabilidade":metodo}

    def momento(self,titulo,chave,*args,**kwargs):
        return self.valores.get(chave)

    def number_input(self,*args,key,**kwargs):
        return self.valores.get(key)

    selectbox = number_input

    def text_input(self,*args,**kwargs):
        return ""

    def checkbox(self,*args,**kwargs):
        return False


class AcoParcial(TestCase):
    def setUp(self):
        self.p = Perfil.soldado(450,200,200,14,14,10)
        self.enterContext(patch("interface_fases.st"))

    def test_obra_dados_ausentes_e_dados_completos(self):
        for metodo in ("Selecionar condição",CENTRO,TOPO,CONTINUA,CRITICO,EXTERNO):
            for m, esperado in [(599.04,"REPROVADO"),(230.4,"PENDENTE")]:
                form = Formulario(metodo,m)
                with self.subTest(metodo=metodo,m=m):
                    checks,_,faltas = concretagem(form,self.p,"soldado",345,"kN·m",1.)
                    self.assertTrue(faltas)
                    self.assertEqual(situacao(checks,faltas,[]), esperado)
                    if m == 599.04:
                        self.assertAlmostEqual(checks[0][2],522.521318,6)

    def test_apoio_aco_com_estabilidade_pendente(self):
        for metodo in (CENTRO, CONTINUA, CRITICO):
            faltas=[]
            form = Formulario(metodo,599.04)
            t = apoio(form,self.p,"soldado",345,"esquerdo","kN·m",1.,faltas)
            self.assertTrue(faltas)
            self.assertIn("teto",t["falha_local"][0])
            self.assertEqual(situacao([t["falha_local"]],faltas,[]),"REPROVADO")
