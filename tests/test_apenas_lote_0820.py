"""Cargas concentradas só em combinação adicional de viga biapoiada."""
import copy
import unittest
import test_csv_0813 as base
from interacao import MODELO_CORTE, MODELO_CRITICAS


LOTE = MODELO_CORTE+"C4;0;3600;7200;91,8;51"
CSV = MODELO_CRITICAS+"C4;3600;1800;75,6\nC4;3600;5400;75,6"
CONF = "final/sem_secoes_criticas"


class Biapoiada(unittest.TestCase):
    def setUp(self):
        self.t = base.Csv0813()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()
        self.editar = self.t.editar
        self.editar(("Vão da viga",7200.),("Momento positivo máximo",129.6),
                    ("Cortante máximo de cálculo",72.),(base.REGIOES,LOTE),
                    ("Número de seções críticas",0))
        self.inicio = self.editar((base.CSV,CSV))

    def test_aceites_distintos_e_revogacao(self):
        self.assertFalse(self.inicio["formulario"][CONF])
        d = self.editar(("Confirmei que não há seções críticas",True),
                        ("Confirmei todas as seções",True),("Confirmei no modelo",True))
        self.assertTrue(d["escopo_sem_secoes_criticas"])
        self.assertTrue(d["cobertura_secoes_criticas_lote"])
        self.assertNotIn("informe as seções críticas",str(d["pendente"]))
        self.assertEqual([s["secao_mm"] for s in d["secoes_criticas_lote"]],[1800.,5400.])
        self.assertEqual(self.t.abrir(d), d)
        e = self.editar((base.CSV,CSV.replace("75,6","75,5")))
        self.assertFalse(e["escopo_sem_secoes_criticas"])
        self.assertFalse(e.get("cobertura_secoes_criticas_lote"))
        f = self.editar((base.CSV,""))
        self.assertIn("zero seções"," ".join(f["pendente"]))

    def test_arquivo_0819_nao_confirma_por_conta_propria(self):
        antigo = copy.deepcopy(self.inicio)
        antigo["versão"] = "0.8.19"
        del antigo["formulario"][CONF]
        self.editar((base.CSV,""))
        novo = self.t.abrir(antigo)
        self.assertEqual(novo[base.DADO],CSV)
        self.assertFalse(novo["formulario"][CONF])
        self.assertIsNone(novo["escopo_sem_secoes_criticas"])
        self.assertNotEqual(novo["situacao"],"ATENDE")
