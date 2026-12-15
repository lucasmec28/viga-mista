"""Regressões F01 e F06. A demanda no laço envolve os dois sentidos de cisalhamento."""
import json
from dataclasses import replace
from io import BytesIO
from math import pi
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, ler_caso
from calculo import verifica
from catalogos import MODOS_BF
from fechamento import calcular_laco
from medidas import faixa_borda
from memoria import conteudo, word, pdf
from test_calculo import referencia

APP = Path(__file__).resolve().parents[1] / "app.py"


class Borda(TestCase):
    def test_f01_resistencia_direcional_e_limite_do_concreto(self):
        c = replace(referencia(), bf_nervura=130., fundo_livre=100., topo_livre=160.,
                    emh=45.5, ec=27000., fu_pino=450.)
        r = verifica(c)
        unitario = (pi*19**2/4)*450/1250
        self.assertEqual((r["rp"],r["rp_max"],r["emh_max"]), (.60,.75,65.5))
        self.assertAlmostEqual(r["q"],.60*unitario)
        self.assertAlmostEqual(r["q_max"],.75*unitario)
        grupo = verifica(replace(c,pinos_linha=2,afast_transv=80.))
        self.assertAlmostEqual(grupo["q_max"],.85*.75*unitario)
        limitado = verifica(replace(c,ec=8500.))
        self.assertLess(limitado["qc"],r["q"])
        self.assertAlmostEqual(limitado["qc"],limitado["q_max"])
        self.assertAlmostEqual(limitado["q"],limitado["q_max"])

    def test_f01_limiar_de_50_mm_e_abertura_desconhecida(self):
        for largura,rp in [(108.,.60),(109.,.75)]:
            c = replace(referencia(), bf_nervura=largura, fundo_livre=largura,
                        topo_livre=largura, emh=40.)
            r = verifica(c)
            self.assertEqual(r["rp_max"],rp)
            self.assertEqual(r["emh_max"],largura-19-40)
        c = replace(referencia(),emh=30.)
        r=verifica(c)
        self.assertEqual((r["rp_max"],r["emh_max"]),(.75,None))
        r=verifica(replace(c,paralelo=True))
        self.assertEqual(r["q"],r["q_max"])

    def test_f06_cota_e_desvio_maximo_do_grupo(self):
        self.assertEqual(faixa_borda([250],165,1,0,False,desvio_mesa=0), (250,250))
        self.assertEqual(faixa_borda([250],165,2,80,False,desvio_mesa=10), (200,220))
        self.assertEqual(faixa_borda([250,250],165,2,80,False,desvio_mesa=10), (200,200))
        self.assertEqual(faixa_borda([250,260],165,2,80,False,desvio_mesa=10), (200,210))
        self.assertEqual(faixa_borda([250],165,2,80,False,folga=10), (187,233))

    def test_f06_encaixe_da_barra_em_relacao_a_mesa_e_a_capa(self):
        for aba,diametro,ok,nervura in ((25,10,True,False),(24,10,False,False),
                                        (35,10,True,False),(36,10,True,True),
                                        (86,10,False,False),(100,None,False,False)):
            with self.subTest(aba=aba,diametro=diametro):
                dados,checks=calcular_laco(76.55,1,100,500,aba,95,diametro,50)
                self.assertEqual(all(t[1]<=t[2] for t in checks),ok)
                self.assertEqual(dados["entra_na_nervura"],nervura)
                self.assertGreaterEqual(dados["area_sugerida_mm2"],dados["area_min_mm2"])

    def test_f06_migracao_requer_face_de_referencia(self):
        antigo=dict(formato=FORMATO,versão="0.8.1",
                    formulario={"borda/aba_laco":30.,"borda/area_laco":78.54})
        campos,avisos=ler_caso(json.dumps(antigo).encode())
        self.assertEqual(campos["borda/area_laco"],78.54)
        self.assertIsNone(campos["borda/aba_laco"])
        self.assertIsNone(campos["borda/diam_laco"])
        self.assertTrue(any("30.0 mm" in a for a in avisos))


class InterfaceBorda(TestCase):
    def setUp(self):
        self.mc = self.enterContext(patch("memoria.conteudo",wraps=conteudo))
        self.down = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.app=AppTest.from_file(str(APP),default_timeout=45).run()
        self.campo("Lado esquerdo","selectbox").select("Borda livre")

    def campo(self,rotulo,tipo="number_input"):
        return next(w for w in getattr(self.app,tipo) if w.label.startswith(rotulo))

    def rodar(self):
        self.app.run()
        self.assertFalse(self.app.exception)

    def json(self):
        return json.loads(next(c.args[1] for c in reversed(self.down.call_args_list)
                               if c.args[0]=="Exportar caso em JSON"))

    def test_f01_envoltoria_da_tracao_e_saidas(self):
        self.campo("Perfil de aço","selectbox").select("W 200 × 19,3")
        self.campo("Pino alinhado","checkbox").check()
        self.campo("Vão da viga").set_value(8500.)
        self.campo("Momento positivo máximo").set_value(70.)
        self.campo("Cortante máximo").set_value(50.)
        self.campo("Largura da nervura bF","selectbox").select(MODOS_BF[1])
        self.campo("Posição do stud","radio").set_value("Deslocado do centro")
        self.rodar()
        for k,x in [("Largura livre no fundo",100.),("Largura livre no topo",160.),
                    ("Desvio do eixo do stud",10.),("Área resistente efetiva",78.54),
                    ("Topo do stud até",30.),("Diâmetro da barra do laço",10.)]:
            self.campo(k).set_value(x)
        self.rodar()
        self.assertIn("L.1.3.7",self.campo("Diâmetro da barra do laço").help)
        self.assertTrue(any("tração no laço" in e.value for e in self.app.error))
        caso=self.json()
        laco=caso["borda"]["laco"]
        self.assertAlmostEqual(laco["TSd_kN"],38.27638,places=4)
        self.assertAlmostEqual(laco["TRd_kN"],34.14783,places=4)
        self.assertEqual(laco["area_sugerida_mm2"],88.04)
        self.assertEqual(caso["resistencia_pino"]["Rp_interacao"],.60)
        self.assertEqual(caso["resistencia_pino"]["Rp_max"],.75)
        args=self.mc.call_args.args
        for nivel in ("Simplificada","Detalhada","Completa"):
            blocos=conteudo(*args[:-1],nivel)
            self.assertTrue(next(v for k,v in blocos if k=="status").startswith("REPROVADO"))
            if nivel=="Completa":
                eq={v.nome:v.resultado for k,v in blocos if k=="eq"}
                self.assertAlmostEqual(eq["Q_max"],laco["QRd_max_kN"])
                self.assertAlmostEqual(eq["T_Sd_U"],laco["TSd_kN"])
                self.assertAlmostEqual(eq["T_Rd_U"],laco["TRd_kN"])
                self.assertAlmostEqual(eq["A_req_U"],laco["area_min_mm2"])
                self.assertEqual(eq["z_inf_U"],55.)
                doc=Document(BytesIO(word(blocos)))
                self.assertIn("REPROVADO",doc.paragraphs[2].text)
            else:
                self.assertTrue(pdf(blocos).startswith(b"%PDF"))
        self.campo("Área resistente efetiva").set_value(88.04)
        self.rodar()
        self.assertFalse(any("tração no laço" in e.value for e in self.app.error))

    def test_f06_impede_dispensa_e_detecta_interferencia_com_a_mesa(self):
        self.campo("Nervuras em relação","radio").set_value("Paralelas")
        self.rodar()
        self.campo("Calcular folgas","checkbox").check()
        self.campo("Menor distância do eixo").set_value(300.)
        self.rodar()
        self.campo("Desvio do grupo em relação ao eixo").set_value(0.)
        self.campo("Desvio do grupo em relação ao centro").set_value(0.)
        self.campo("Folga lateral mínima").set_value(10.)
        self.rodar()
        dados=self.json()
        self.assertEqual(dados["borda"]["faixa_mm"],[250.,250.])
        self.assertTrue(any("distância incompatível" in v for v in dados["pendente"]))
        self.campo("Menor distância do eixo").set_value(250.)
        self.rodar()
        self.campo("Topo do stud até").set_value(100.)
        self.campo("Área resistente efetiva").set_value(100.)
        self.rodar()
        self.assertTrue(any("posição do laço" in e.value for e in self.app.error))
        self.campo("Diâmetro da barra do laço").set_value(10.)
        self.rodar()
        self.assertTrue(any("espaço para a barra" in e.value for e in self.app.error))
        self.campo("Topo do stud até").set_value(36.)
        self.rodar()
        self.assertTrue(any(w.label.startswith("Encaixe do laço") for w in self.app.text_input))
        self.campo("Topo do stud até").set_value(30.)
        self.rodar()
        self.assertFalse(any(w.label.startswith("Encaixe do laço") for w in self.app.text_input))
        self.assertFalse(any(v.startswith("Borda") for v in self.json()["pendente"]))
