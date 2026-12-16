"""D01. A leitura dos zeros e do pico não pode mudar a região de um conector."""
from dataclasses import replace
from math import nextafter
import unittest

from calculo import Caso, Perfil, verifica
from equilibrio import conferir_equilibrio
from fases import DIST_MCR, DIST_SIMPL, cdist_l1
from fechamento import situacao
from interface_fases import resultados_apoio


def apoio(m):
    return dict(titulo="Apoio misto", msd=m, mista=dict(
        area=650., fys=500., cobr_eixo=30., metodo=DIST_SIMPL, uniforme=True))


class DiagramaUniforme(unittest.TestCase):
    def setUp(self):
        # M(u) = (1−u)(2579,2u−322,4) com u = x/L. Zeros 1/8 e 1, pico 9/16.
        self.c = Caso(Perfil.soldado(324,160,160,12,12,14),12000,345,30,30000,50,110,
                      550,550,135,True,19,450,95,105,10,1,0,334,161,0,True,None,
                      493.675,241.8,6750,True,1500,12000,exige_completa=True,fundo_livre=135)
        self.a = {"esquerdo":apoio(322.4), "direito":dict(msd=0.)}

    def test_estacao_1497_e_fechamento_completo(self):
        for ze, n, mrd, estado in [(1490.,16,495.31,"PENDENTE"), (1500.,15,491.03,"REPROVADO")]:
            c = replace(self.c,nulo_esq=ze)
            r = verifica(c)
            self.assertEqual((r["ne"],r["nd"]),(n,16))
            self.assertAlmostEqual(r["mrd"],mrd,2)
            eq = conferir_equilibrio(c,self.a)
            self.assertFalse(eq["exige_justificativa"])
            faltas = [eq["mensagem"]] if eq["bloqueia"] else []
            self.assertEqual(situacao(r["checks"],faltas,[]),estado)
            args = (c,r,"Entrada manual","esquerdo",self.a["esquerdo"],self.a)
            if ze == 1490.:
                self.assertTrue(eq["bloqueia"])
                self.assertIn("1500 / 6750 / 12000",eq["mensagem"])
                with self.assertRaisesRegex(ValueError,"estação de pinos.*1497"):
                    resultados_apoio(*args)
            else:
                self.assertFalse(eq["bloqueia"])
                _, d = resultados_apoio(*args)
                self.assertEqual(d["pinos"],5)

    def test_espelho_e_zeros_nos_dois_apoios(self):
        c = replace(self.c,nulo_esq=0.,nulo_dir=10510.,x_max=5250.,estacoes_reais=(10503.,))
        a = {"direito":apoio(322.4), "esquerdo":dict(msd=0.)}
        self.assertIn("10503 mm",conferir_equilibrio(c,a)["mensagem"])
        self.assertFalse(conferir_equilibrio(replace(c,nulo_dir=10500.),a)["bloqueia"])
        a = {lado:apoio(135.) for lado in a}
        c = replace(self.c,msd=45.,vsd=60.,x_max=6000.,nulo_esq=3000.,nulo_dir=9000.,
                    primeira=83.,passo=194.)
        self.assertFalse(conferir_equilibrio(c,a)["bloqueia"])
        for k,v,x in (("nulo_esq",2990.,2993),("nulo_dir",9010.,9007)):
            d = conferir_equilibrio(replace(c,**{k:v}),a)
            self.assertIn(f"x = {x} mm",d["mensagem"])

    def test_limite_aberto_e_pico_entre_estacoes_reais(self):
        # O pino exatamente no limite não pertence a nenhum lado.
        for x in (6750.,6750.0002,6750.0004):
            c = replace(self.c,x_max=6750.0004,estacoes_reais=(x,))
            self.assertIn("estação de pinos",conferir_equilibrio(c,self.a)["mensagem"])
        for x in (1499.9998,1500.,1500.0002):
            c = replace(self.c,nulo_esq=x,estacoes_reais=(1500.,))
            self.assertEqual(conferir_equilibrio(c,self.a)["bloqueia"], x!=1500.)

    def test_contencao_e_secao_critica(self):
        c = replace(self.c,msd=45.,vsd=60.,x_max=6000.,nulo_esq=2999.9,nulo_dir=9000.)
        a = {"esquerdo":dict(msd=135.), "direito":apoio(135.)}
        self.assertFalse(conferir_equilibrio(c,a)["bloqueia"])
        a["esquerdo"]["aco"] = dict(lb=2999.95)
        self.assertIn("seção em x = 2999,95",conferir_equilibrio(c,a)["mensagem"])
        d = conferir_equilibrio(replace(self.c,x_max=6750.25),self.a,[(6750.1,self.c.msd)])
        self.assertIn("seção em x = 6750,1",d["mensagem"])

    def test_sem_troca_de_regiao(self):
        for v in (nextafter(1500.,0.),1499.9,1500.49):
            self.assertFalse(conferir_equilibrio(replace(self.c,nulo_esq=v),self.a)["bloqueia"])
        for campo, valor in (("nulo_esq",1502.),("x_max",6755.),("nulo_dir",11999.9)):
            self.assertTrue(conferir_equilibrio(replace(self.c,**{campo:valor}),self.a)["bloqueia"])
        # As tolerâncias de arredondamento de M dependem da unidade.
        self.assertAlmostEqual(cdist_l1(12000,3001,6000,9000,.45,1.35,1.35)["cdist"],1.67)
        with self.assertRaisesRegex(ValueError,"zero, pico, zero"):
            cdist_l1(12000,3001,6000,9000,.45,1.35,1.35,conv=.01)

    def test_outras_hipoteses_nao_inferem_parabola(self):
        c = replace(self.c,nulo_esq=1490.)
        for metodo,uniforme in ((DIST_MCR,True),(DIST_SIMPL,False)):
            self.a["esquerdo"]["mista"].update(metodo=metodo,uniforme=uniforme)
            d = conferir_equilibrio(c,self.a)
            self.assertFalse(d["bloqueia"])
            self.assertIsNone(d["diagrama"])
