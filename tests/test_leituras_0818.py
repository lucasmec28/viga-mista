"""A tolerância de associação entre leituras não é margem de resistência."""
from unittest import TestCase
from unittest.mock import patch
from calculo import Perfil
from fases import CONTINUA, TRACIONADA, limites_locais
from fechamento import situacao
from interface_fases import conferir_obra_assinada


class LeituraAssinada(TestCase):
    def setUp(self):
        self.p = Perfil.soldado(420,180,180,14,14,9)
        self.teto = limites_locais(self.p, "soldado", 345)["teto_aco"]
        self.assertAlmostEqual(self.teto,429.32552727)
        self.enterContext(patch("interface_fases.st.warning"))

    def decisao(self,campo,pico,leitura,resistencia,unid,conv):
        positivo = dict(msd=pico,mrd=resistencia,mesa="superior",metodo=CONTINUA)
        negativo = dict(msd=160.,m2=-100.,mcl=-80.,mesa="inferior",metodo=TRACIONADA,
                        titulo="Construção • momento negativo • trecho 1")
        negativo[campo] = leitura
        checks = [("positivo",pico,resistencia,"kN·m","")]
        pendencias = []
        conferir_obra_assinada([positivo,negativo],checks,pendencias,self.p,"soldado",345,unid,conv)
        return checks, situacao(checks,pendencias,[])

    def test_ultrapassagem_mesmo_dentro_da_tolerancia(self):
        for campo in ("mcl","m2"):
            for unid,conv in (("kgf·m",.01),("kgf·m",.00980665),("kN·m",1.)):
                checks,status = self.decisao(campo,429.32533,429.32573,self.teto,unid,conv)
                self.assertEqual(status,"REPROVADO")
                self.assertIn(campo.upper(),checks[-1][0])
                self.assertEqual(self.decisao(campo,429.32533,429.3255,self.teto,unid,conv)[1],"ATENDE")

    def test_acima_da_resistencia_do_trecho_sem_prova_de_falha_da_secao(self):
        _,status = self.decisao("mcl",300.,300.0004,300.0001,"kN·m",1.)
        self.assertEqual(status,"PENDENTE")
