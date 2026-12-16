"""Troca de grupos e de hipóteses na envoltória de viga biapoiada."""
import unittest
import test_persistencia_0811 as base
from arquivos import PASSO_TRANSVERSAL as EIXO, GRUPO, VAO


P = GRUPO[0]
ENV = "A envoltória tem momento negativo interno?"
SIM = "Sim, verificado à parte"
PROVA = "final/neg_interno/prova"
ZE, ZD = "final/biap/zero_e", "final/biap/zero_d"


class Grupos(unittest.TestCase):
    def setUp(self):
        self.t = base.Persistencia()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()
        self.editar = self.t.editar

    def test_dois_tres_dois_com_e_sem_ocultacao(self):
        self.editar(("Nervuras em relação","Paralelas"),(P,2))
        dois = self.editar((EIXO,83.))
        self.editar((P,1))
        self.editar((P,3))
        tres = self.editar((EIXO,50.))
        self.assertEqual(self.editar((P,2)), dois)
        self.assertTrue(any("83,00 mm" in c.value for c in self.t.app.info))
        self.assertEqual(self.editar((P,3)), tres)
        self.assertEqual(self.editar((P,2)), dois)
        self.assertEqual(self.t.abrir(dois),dois)
        self.assertEqual(self.editar((P,3))["formulario"][EIXO],80.)

    def test_ultima_edicao_e_orientacao(self):
        self.editar((P,2))
        self.editar((EIXO,82.),(P,3))
        self.assertEqual(self.editar((P,2))["formulario"][EIXO],82.)
        self.editar(("Nervuras em relação","Paralelas"))
        self.editar((EIXO,81.))
        self.assertEqual(self.editar(("Nervuras em relação","Perpendiculares"))["formulario"][EIXO],82.)
        self.assertEqual(self.editar(("Nervuras em relação","Paralelas"))["formulario"][EIXO],81.)

    def test_inversao_zeros_e_prova_separados(self):
        self.editar((VAO,6000.),(ENV,SIM))
        self.t.app.text_input(key="vm/0/"+PROVA).set_value("Apoio R02")
        d = self.editar(("Zero esquerdo da região",300.),("Zero direito da região",5700.))
        e = self.editar((ENV,"Sim, pendente"))
        self.assertNotIn(PROVA,e["formulario"])
        self.assertEqual(e["formulario"][ZE],300.)
        self.assertEqual(e["formulario"][ZD],5700.)
        f = self.editar((ENV,"Não"))
        self.assertTrue({PROVA,ZE,ZD}.isdisjoint(f["formulario"]))
        self.assertEqual(self.editar((ENV,SIM)),d)
        self.editar((ENV,"Não"))
        self.editar((VAO,7500.))
        g = self.editar((ENV,SIM))["formulario"]
        self.assertEqual((g[ZE],g[ZD],g[PROVA]),(None,None,""))
        self.editar((ENV,"Não"))
        self.editar((VAO,6000.))
        self.assertEqual(self.editar((ENV,SIM)),d)
        self.t.abrir(f)
        self.assertEqual(self.editar((ENV,SIM))["formulario"][PROVA],"")
