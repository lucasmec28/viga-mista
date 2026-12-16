"""B02. Limites de cortante que decorrem de um diagrama declarado."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from calculo import Caso, Perfil, verifica
from equilibrio import conferir_cortante_obra, conferir_equilibrio
from fases import CENTRAL, CENTRO, DIST_MCR, DIST_SIMPL, GERAL, TOPO, UNIFORME
from fechamento import situacao
from interface_fases import concretagem


def apoios(me, md, metodo=DIST_SIMPL, uniforme=True):
    # A declaração em apenas um dos apoios caracteriza o tramo.
    return {"esquerdo": dict(msd=me, mista=dict(metodo=metodo, uniforme=uniforme)),
            "direito": dict(msd=md)}


class TramoContinuo(unittest.TestCase):
    def setUp(self):
        # M = −300 + 400 x − 100 x² em metros, V = 400 − 200 x em kN.
        self.c = Caso(Perfil.soldado(350,180,180,18,18,6),4000,300,30,28000,50,110,
                      2000,2000,134,True,19,450,95,105,10,1,0,100,50,0,True,None,
                      100,320,2000,True,1000,3000,False,True,fundo_livre=134)
        self.apoios = apoios(300,300)

    def test_uniforme_bloqueia_mesmo_quando_secante_atende(self):
        for v in (0., 290., 320., 399.99, 400., 401.):
            c = replace(self.c, vsd=v)
            eq = conferir_equilibrio(c,self.apoios)
            self.assertEqual(eq["v_secante_kN"],300.)
            self.assertEqual(eq["v_min_kN"],400.)
            self.assertEqual(eq["diagrama"]["m0_kNm"],400.)
            self.assertEqual(eq["bloqueia"],v<400)
            self.assertFalse(eq["exige_justificativa"])
            self.assertEqual(eq, json.loads(json.dumps(eq,allow_nan=False)))
            if eq["bloqueia"]:
                self.assertIn("400 kN",eq["mensagem"])
                self.assertIn("Tabela L.1",eq["mensagem"])
            self.assertEqual(c.vsd,v)
        self.assertLess(self.c.vsd,verifica(self.c)["vrd"])
        self.assertGreater(400.,verifica(self.c)["vrd"])

    def test_zeros_arredondados_nao_substituem_m0(self):
        c = replace(self.c,vao=3000,nulo_esq=633.975,x_max=1500,nulo_dir=2366.025,vsd=330)
        eq = conferir_equilibrio(c,apoios(200,200))
        self.assertLess(eq["v_secante_kN"],330)
        self.assertAlmostEqual(eq["v_min_kN"],400.)
        self.assertTrue(eq["bloqueia"])
        self.assertFalse(conferir_equilibrio(replace(c,vsd=400),apoios(200,200))["bloqueia"])

    def test_extremos_desiguais_nos_dois_sentidos(self):
        # M = −125 + 150 x − 25 x². V varia de +150 a −100.
        # O pico é 100 em x = 3 m e o segundo zero está no apoio.
        for espelho in (False,True):
            c = replace(self.c,vao=5000,vsd=130,nulo_esq=0 if espelho else 1000,
                        x_max=2000 if espelho else 3000,nulo_dir=4000 if espelho else 5000)
            a = apoios(0,125) if espelho else apoios(125,0)
            if espelho:
                a["direito"]["mista"] = a["esquerdo"].pop("mista")
            eq = conferir_equilibrio(c,a)
            self.assertEqual(eq["diagrama"]["delta_apoios_kNm"],125.)
            self.assertAlmostEqual(eq["diagrama"]["m0_kNm"],156.25)
            self.assertAlmostEqual(eq["v_min_kN"],150.)
            self.assertTrue(eq["bloqueia"])
            self.assertFalse(conferir_equilibrio(replace(c,vsd=150),a)["bloqueia"])

    def test_dois_extremos_negativos_distintos(self):
        # M = 100 − 25 (x − 3,5)², com zeros em 1,5 e 5,5 m.
        # V = 175 − 50 x. O termo 4 M0/L daria só 150.
        c = replace(self.c,vao=6000,vsd=160,nulo_esq=1500,x_max=3500,nulo_dir=5500)
        eq = conferir_equilibrio(c,apoios(206.25,56.25))
        self.assertEqual(eq["diagrama"]["delta_apoios_kNm"],150.)
        self.assertAlmostEqual(eq["v_min_kN"],175.)
        self.assertTrue(eq["bloqueia"])

    def test_sem_confirmacao_sem_inferencia(self):
        for a in (apoios(300,300,uniforme=False), apoios(300,300,DIST_MCR),
                  {"esquerdo":self.apoios["esquerdo"]}, {}):
            eq = conferir_equilibrio(self.c,a)
            self.assertIsNone(eq["diagrama"])
            self.assertFalse(eq["bloqueia"])
        eq = conferir_equilibrio(replace(self.c,nulo_esq=980),self.apoios)
        self.assertIsNone(eq["diagrama"])
        # Saltos só podem ser justificados quando o diagrama admite binários.
        c = replace(self.c,vsd=400)
        for confirmou in (True, False):
            eq = conferir_equilibrio(c,apoios(300,300,uniforme=confirmou),[(1999.,70.)])
            self.assertEqual(eq["bloqueia"],confirmou)
            self.assertNotEqual(eq["exige_justificativa"],confirmou)

    def test_meia_unidade_da_ultima_casa(self):
        c = replace(self.c,vsd=399.999)
        self.assertFalse(conferir_equilibrio(c,self.apoios)["bloqueia"])
        self.assertTrue(conferir_equilibrio(replace(c,vsd=399.997),self.apoios)["bloqueia"])
        for conv in (1.,.01,.00980665):
            d = conferir_equilibrio(c,self.apoios,conv=conv)["diagrama"]
            self.assertAlmostEqual(d["limite_kN"],4000*(400-.001*conv)/4000.005)


class Obra(unittest.TestCase):
    def test_tabelados_e_geral(self):
        trecho = dict(metodo=TOPO,mesa="superior",lb=2000.,msd=210.)
        for padrao,fator in ((UNIFORME,4),(CENTRAL,2)):
            trecho["diagrama"] = padrao
            v = fator*105.
            for informado in (0.,v-.01,v,v+10):
                eq = conferir_cortante_obra(trecho,informado)
                self.assertEqual(eq["bloqueia"],informado<v)
                self.assertEqual(eq["fator"],fator)
                self.assertEqual(eq["v_min_kN"],v)
            self.assertFalse(conferir_cortante_obra(trecho,v-.001)["bloqueia"])
            self.assertTrue(conferir_cortante_obra(trecho,v-.001,.01)["bloqueia"])
        for alteracao in (dict(diagrama=GERAL),dict(metodo=CENTRO),dict(mesa="inferior")):
            self.assertIsNone(conferir_cortante_obra({**trecho,**alteracao},1.))
        self.assertIsNone(conferir_cortante_obra(trecho,None))

    def test_concretagem_trecho_simples_local(self):
        class Form:
            valores = {"Vão da viga entre eixos de apoio (mm)":6500.,
                       "obra/positivo/0/estabilidade":TOPO,"obra/positivo/0/diagrama":UNIFORME,
                       "obra/positivo/0/lb":2000,"obra/positivo/0/zg":160,
                       "obra/positivo/0/msd/":210,"obra/negativo/0/msd/":0,
                       "obra/positivo/n":1,"obra/negativo/n":1,"obra/els":False}

            def number_input(self,*args,key,**kwargs):
                return self.valores[key]
            checkbox = selectbox = number_input

            def momento(self,rotulo,key,*args,**kwargs):
                return self.valores[key]

        p = Perfil.soldado(320,180,180,15,15,6)
        form = Form()
        # Mesmo com leitura insuficiente, o mínimo nominal de 420 kN supera VRd.
        for padrao,v,esperado in ((UNIFORME,320,"REPROVADO"), (UNIFORME,420,"REPROVADO"),
                                  (CENTRAL,210,"ATENDE"), (CENTRAL,209,"PENDENTE")):
            form.valores.update({"obra/vsd":v, "obra/positivo/0/diagrama":padrao})
            with patch("interface_fases.st"):
                checks,detalhes,faltas = concretagem(form,p,"Entrada manual",345,"kN·m",1.)
            eq = detalhes[0]["equilibrio_obra"]
            self.assertEqual(eq["v_informado_kN"],v)
            self.assertEqual(eq["comprimento_mm"],2000)
            self.assertEqual(situacao(checks,faltas,[]),esperado)
            self.assertEqual(eq["bloqueia"],bool(faltas))
