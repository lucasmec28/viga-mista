"""A02 e R01. Encaixe do grupo de pinos e distribuição pelas coordenadas dos painéis."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
import streamlit as st
from streamlit.testing.v1 import AppTest

from calculo import Caso, verifica
from catalogos import MODOS_BF, perfil_catalogo
from equacoes import avaliar
from interacao import verificar_lote
from medidas import faixa_transversal
from memoria import conteudo, pdf, word
from test_figuras_082 import desenho
from test_memorias_082 import blocos, caso, equacoes, texto_memoria


APP = Path(__file__).resolve().parents[1] / "app.py"
# Hipótese de ensaio. Os eixos reais dependem da montagem das chapas.
EIXOS = tuple(100+i*795+j*268 for i in range(8) for j in range(3))


def paralelo(**dados):
    c = replace(caso(), passo=150., primeira=100., sobre_alma=True, bf_nervura=100.,
                fundo_livre=160., topo_livre=100., largura_mh_real=130., passo_nervuras=305.,
                desvio_stud=50., desvio_mesa=0., folga_solda=10.)
    return replace(c, **dados)


class Conectores(TestCase):
    def test_a02_folgas_geometria_memorias_e_desenho(self):
        c = paralelo()
        r = verifica(c)
        self.assertEqual(r["folgas_nervura"],{"fundo":20.5, "meia altura":5.5, "topo":-9.5})
        self.assertEqual([(n,s,d) for n,s,d,*_ in r["checks"] if s>d],
                         [("Ocupação no topo da nervura",119.,100.)])
        eixos, textos = desenho(c)
        self.assertEqual(eixos,[50.])
        self.assertIn("Não cabe · topo",textos)
        for nivel in ("Simplificada","Detalhada","Completa"):
            b = blocos(c,r,r["checks"],{},nivel)
            self.assertIn("topo -9,50 mm",texto_memoria(b))
            self.assertTrue(Document(BytesIO(word(b))).paragraphs[2].text.startswith("REPROVADO"))
            if nivel != "Completa":
                self.assertTrue(pdf(b).startswith(b"%PDF"))
        self.assertEqual(equacoes(b)["folga_topo"],-9.5)
        for _, _, a, d, valores, sol, res, _ in (v for k,v in b if k=="criterio"):
            self.assertAlmostEqual(avaliar(a,valores),sol)
            self.assertAlmostEqual(avaliar(d,valores),res)

    def test_a02_grupo_deslocado_e_desvio_limite(self):
        self.assertEqual(verifica(paralelo(desvio_stud=40.5))["folgas_nervura"]["topo"],0)
        c = paralelo(pinos_linha=2, afast_transv=80., sobre_alma=False, desvio_stud=11.,
                     bf_nervura=127., topo_livre=127., largura_mh_real=143.5)
        r = verifica(c)
        self.assertEqual(r["folgas_nervura"]["topo"],3.)
        self.assertEqual(faixa_transversal(165,160,127,2,desvio_fundo=11,folga=10),(76,86))
        self.assertEqual(faixa_transversal(165,160,127,2,desvio_mesa=12,desvio_fundo=11,
                                          folga=20),(76,79))
        self.assertEqual(desenho(c)[0],[-29.,51.])
        self.assertEqual(verifica(replace(c,desvio_stud=15.))["folgas_nervura"]["topo"],-1.)

    def test_a02_passo_e_aberturas_nas_duas_orientacoes(self):
        for orientacao in (False, True):
            for fundo,topo in ((350.,390.),(305.,140.),(100.,305.)):
                with self.assertRaisesRegex(ValueError,"passo"):
                    verifica(paralelo(paralelo=orientacao,fundo_livre=fundo,topo_livre=topo))
        self.assertTrue(any(n.startswith("Compatibilidade") and s>d
                            for n,s,d,*_ in verifica(paralelo(bf_nervura=134))["checks"]))

    def test_r01_projeto_por_painel_sem_ajuste_automatico_dos_eixos(self):
        c = Caso(perfil_catalogo("W 250 × 17,9"),6400,345,30,27000,75,140,800,800,118,
                 False,19,450,120,135,10,1,49.5,268,100,0,True,268,75,50,3300,False,
                 exige_completa=True,fundo_livre=118,desvio_stud=0,passo_nervuras=268)
        r = verifica(c)
        self.assertEqual((r["ne"],r["nd"],r["posicoes"][12],r["eta"]),(12,12,3316,1.))
        with self.assertRaisesRegex(ValueError,"malha"):
            verifica(replace(c,estacoes_reais=EIXOS))
        real = replace(c,estacoes_reais=EIXOS,eixos_projeto=True)
        r = verifica(real)
        self.assertEqual((r["ne"],r["nd"],r["posicoes"][12]),(13,11,3280))
        self.assertAlmostEqual(r["eta"],.92983337347,places=9)
        self.assertFalse(r["malha_uniforme"])
        self.assertEqual((r["passo_min"],r["passo_max"],r["passo_fix_forma"]),(259,268,268))
        self.assertEqual([t["n"] for t in verificar_lote(real,[("A",0,3300,6400,75)])],[13,11])
        with self.assertRaisesRegex(ValueError,"passo"):
            verifica(replace(real,estacoes_reais=(100.,200.,468.)))
        with self.assertRaisesRegex(ValueError,"lista"):
            verifica(replace(c,eixos_projeto=True))


class Interface(TestCase):
    def setUp(self):
        download = patch("streamlit.download_button",wraps=st.download_button)
        self.baixar = download.start()
        self.addCleanup(download.stop)
        self.app = AppTest.from_file(str(APP),default_timeout=45).run()

    def campo(self, label, tipo="number_input"):
        return next(w for w in getattr(self.app,tipo) if w.label.startswith(label))

    def dados(self):
        self.assertFalse(self.app.exception)
        return json.loads(next(call.args[1] for call in reversed(self.baixar.call_args_list)
                               if call.args[0]=="Exportar caso em JSON"))

    def test_a02_desvio_na_tela(self):
        self.campo("Nervuras em relação","radio").set_value("Paralelas")
        self.campo("Largura da nervura","selectbox").select(MODOS_BF[1])
        self.campo("Pino alinhado","checkbox").check().run()
        self.campo("Calcular folgas","checkbox").check()
        self.campo("Largura livre no fundo").set_value(160.)
        self.campo("Largura livre no topo").set_value(100.)
        self.campo("Espaçamento longitudinal").set_value(150.).run()
        self.campo("Desvio do grupo em relação ao centro").set_value(50.)
        self.campo("Folga lateral mínima").set_value(10.).run()
        d = self.dados()
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual(d["folgas_nervura_mm"]["topo"],-9.5)
        self.assertTrue(any("9,50 mm no topo" in x.value and "40,50" in x.value and "119,00" in x.value
                            for x in self.app.error))
        self.campo("Largura livre no fundo").set_value(350.)
        self.campo("Largura livre no topo").set_value(390.).run()
        self.assertFalse(self.app.metric)
        self.assertTrue(any("passo" in x.value for x in self.app.error))

    def test_r01_edicao_referencia_e_restauracao(self):
        self.campo("Steel deck","selectbox").select("MBP • SD-75/795")
        self.campo("Perfil de aço","selectbox").select("W 250 × 17,9")
        self.campo("Altura total da laje").set_value(140.)
        self.campo("Altura do pino").set_value(120.)
        self.campo("Comprimento comercial","selectbox").select(135)
        self.campo("Momento positivo máximo").set_value(75.)
        self.campo("Vão da viga").set_value(6400.)
        self.campo("Pino alinhado","checkbox").check()
        self.campo("Momento máximo no meio","checkbox").uncheck().run()
        self.campo("Distância do apoio esquerdo a M").set_value(3300.).run()
        self.assertTrue(any("795 mm" in x.value and "804 mm" in x.value for x in self.app.warning))
        self.assertTrue(any("modulação" in x for x in self.dados()["verificacoes_externas_pendentes"]))
        self.campo("Posições das estações","text_area").set_value(";".join(map(str,EIXOS))).run()
        self.assertTrue(any("malha" in x.value for x in self.app.error))
        modo = self.campo("Usar coordenadas de projeto","checkbox")
        self.assertIn("L.4.3",modo.help)
        with patch("memoria.conteudo",wraps=conteudo) as memoria:
            modo.check().run()
            d = self.dados()
            self.assertEqual([t["n"] for t in d["interacao_trechos"]],[13,11])
            self.assertEqual(d["situacao"],"REPROVADO")
            self.assertIn("Coordenadas de projeto por painel",texto_memoria(conteudo(*memoria.call_args.args)))
        self.app.file_uploader[0].upload("painel.json",json.dumps(d).encode(),"application/json").run()
        self.app.button[0].click().run()
        self.assertTrue(self.campo("Usar coordenadas de projeto","checkbox").value)
        self.assertEqual(tuple(self.dados()["estações_mm"]),EIXOS)
