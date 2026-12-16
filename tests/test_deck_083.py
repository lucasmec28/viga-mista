"""F02 e F03. Folga bilateral e encaixe do pino no corte da nervura."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from arquivos import FORMATO
from calculo import verifica
from catalogos import MODOS_BF, perfil_catalogo
from equacoes import desenvolvimento, avaliar
from memoria import conteudo, word
from test_calculo import referencia

APP = Path(__file__).resolve().parents[1] / "app.py"
POLY = "ArcelorMittal Perfilor • Polydeck 59S"
MEDIDO = "Informar eₘₕ medido"


def corte(**opcoes):
    c = replace(referencia(), perfil=perfil_catalogo("W 200 × 26,6"), vao=6500,
                largura_esq=812.5, largura_dir=812.5, x_max=3250, ec=27000, hf=59,
                altura_laje=120, fu_pino=450, comprimento_comercial=110, altura_pino=105,
                passo=210, primeira=100, msd=210, vsd=130, exige_completa=True, bf_nervura=92,
                fundo_livre=58, topo_livre=126, largura_mh_real=92, passo_nervuras=210, emh=36.5)
    return replace(c, **opcoes)


class Geometria(TestCase):
    def test_F02_menor_folga_e_interacao(self):
        for e in (36.501, 50):
            with self.assertRaisesRegex(ValueError, "folga"):
                verifica(corte(emh=e))
        r = verifica(corte())
        self.assertEqual(r["rp"], .60)
        self.assertEqual(r["n_integral"], 18)
        self.assertAlmostEqual(r["eta"], .85642548)
        self.assertAlmostEqual(r["mrd"], 206.856, places=3)

    def test_F02_abertura_independente_nao_substitui_trapezio(self):
        with self.assertRaisesRegex(ValueError, "trapézio"):
            verifica(corte(largura_mh_real=180, emh=80.5, desvio_stud=0))
        with self.assertRaisesRegex(ValueError, "passo"):
            verifica(corte(topo_livre=212, largura_mh_real=135, passo=420))
        # Paredes escalonadas. bF pode ser diferente da largura real em hF/2.
        self.assertEqual(verifica(corte(topo_livre=None, largura_mh_real=84, emh=32.5,
                                        paredes_retas=False))["rp"], .60)

    def test_F03_fundo_topo_medida_e_desvio(self):
        for d in (25, None):
            for f,t,face in ((58,126,"fundo"),(126,58,"topo")):
                with self.subTest(desvio=d, abertura=face):
                    c = corte(fundo_livre=f, topo_livre=t, bf_nervura=min(t,92), emh=11.5, desvio_stud=d)
                    r = verifica(c)
                    self.assertEqual(r["desvio_nervura"], 25)
                    self.assertEqual(r["folgas_nervura"][face], -5.5)
                    titulo = "Fuste na nervura • "+face
                    linha = next(x for x in r["checks"] if x[0]==titulo)
                    self.assertEqual(linha[1:3], (69,58))
                    itens = desenvolvimento(c, r, r["checks"], {})
                    eq = next(x for k,x in itens if k=="eq" and x.nome=="folga_"+face)
                    self.assertEqual(eq.resultado, -5.5)
                    _,_,a,b,v,*_ = next(x for k,x in itens if k=="criterio" and x[0]==titulo)
                    self.assertEqual((avaliar(a,v),avaliar(b,v)), (69,58))

    def test_F03_dois_fustes_sobrepostos_e_folga_limite(self):
        r = verifica(corte(desvio_stud=19.5, emh=17, pinos_linha=2, afast_transv=80))
        self.assertEqual(r["folgas_nervura"]["fundo"], 0)
        self.assertEqual(next(x[1:3] for x in r["checks"] if x[0]=="Fuste na nervura • fundo"),(58,58))


class Tela(TestCase):
    def setUp(self):
        self.tela=AppTest.from_file(str(APP),default_timeout=35).run()

    def campo(self, rotulo, tipo="number_input"):
        return next(x for x in getattr(self.tela,tipo) if x.label.startswith(rotulo))

    def trapezio(self):
        self.campo("Steel deck","selectbox").select(POLY)
        self.campo("Altura total da laje").set_value(120.).run()
        self.campo("Largura da nervura bF","selectbox").select(MODOS_BF[1]).run()
        self.campo("Largura livre no fundo").set_value(58.)
        self.campo("Largura livre no topo").set_value(126.)

    def test_F02_folga_impossivel_bloqueia_memoria(self):
        self.trapezio()
        self.campo("Posição do stud","radio").set_value(MEDIDO).run()
        self.campo("Menor eₘₕ").set_value(50.).run()
        self.assertFalse(self.tela.exception)
        self.assertFalse(self.tela.metric)
        self.assertTrue(any("36,50" in msg.value for msg in self.tela.error))
        self.assertFalse(any("memória em" in x.label for x in self.tela.get("download_button")))
        self.campo("Menor eₘₕ").set_value(36.5).run()
        self.assertTrue(self.tela.metric)
        self.assertFalse(self.tela.exception)

    def test_F03_fuste_intercepta_fundo_e_reprova_memoria(self):
        self.trapezio()
        self.campo("Perfil de aço","selectbox").select("W 200 × 19,3")
        self.campo("Pino alinhado","checkbox").check()
        self.campo("Altura do pino").set_value(100.)
        self.campo("Momento positivo máximo").set_value(70.)
        self.campo("Cortante máximo").set_value(50.)
        self.campo("Posição do stud","radio").set_value("Deslocado do centro").run()
        with patch("memoria.conteudo", wraps=conteudo) as gerar:
            self.campo("Desvio do eixo do stud").set_value(25.).run()
            self.assertFalse(self.tela.exception)
            self.assertTrue(any("5,50 mm no fundo" in msg.value for msg in self.tela.error))
            c,r,checks,meta,pend,figs,_=gerar.call_args.args
            self.assertEqual(meta["folgas_nervura_mm"]["fundo"], -5.5)
            doc = Document(BytesIO(word(conteudo(c,r,checks,meta,pend,figs,"Completa"))))
            self.assertTrue(doc.paragraphs[2].text.startswith("REPROVADO"))

    def test_F02_catalogo_sem_cota_exata_e_importacao_082(self):
        self.campo("Posição do stud","radio").set_value(MEDIDO).run()
        self.campo("Menor eₘₕ").set_value(60.).run()
        self.assertFalse(self.tela.metric)
        form = self.tela.session_state["ultimo_formulario"].copy()
        del form["stud/mh_medida/"+form["Steel deck"]]
        antigo = json.dumps({"versão":"0.8.2","formato":FORMATO,"formulario":form}).encode()
        self.tela.file_uploader[0].upload("anterior.json",antigo,"application/json").run()
        self.tela.button[0].click().run()
        self.assertFalse(self.tela.exception)
        self.assertFalse(self.tela.metric)
        self.assertEqual(self.campo("Menor eₘₕ").value,60.)
        # O fundo de 134 mm é uma cota inferior. A largura pode ser maior em hF/2.
        with patch("memoria.conteudo",wraps=conteudo) as gerar:
            self.campo("Largura livre da nervura na meia altura").set_value(150.).run()
            self.assertTrue(self.tela.metric)
            self.assertEqual(gerar.call_args.args[1]["desvio_nervura"],5.5)
            self.assertEqual(gerar.call_args.args[1]["folgas_nervura"],{"fundo":52.})
            self.assertEqual(gerar.call_args.args[1]["rp"],.75)
