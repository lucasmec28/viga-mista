"""Auditoria 0.8.3, A06 a A09. Referências, seções e preservação dos resultados."""
from dataclasses import replace
from io import BytesIO
from pathlib import Path
import json
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import quantidade_secao, secao_critica, verifica
from catalogos import perfil_catalogo
from fases import limite_fla
from interacao import MODELO, MODELO_CRITICAS, criticas_lote, ler_regioes, separar_secoes
from interface_fases import FIXA
from memoria import pdf, word
from test_memorias_082 import blocos, caso, equacoes, texto_memoria


class Resultados(TestCase):
    def test_a06_referencia_elu_distinta_da_origem_els(self):
        c = replace(caso(), nulo_esq=120., nulo_dir=6350.)
        r = verifica(c)
        formulario = {"final/neg_interno/status":"Sim, verificado à parte",
                      "final/neg_interno/prova":"NEG-V13-rev02-ELU"}
        meta = dict(formulario=formulario, confirmacoes_els={"operacao":{"referencia":"FLECHA-ELS"}})
        for nivel in ("Simplificada","Detalhada","Completa"):
            with self.subTest(nivel=nivel):
                itens = blocos(c, r, r["checks"], meta, nivel)
                doc = Document(BytesIO(word(itens)))
                linhas = [tuple(cell.text for cell in row.cells) for table in doc.tables for row in table.rows]
                self.assertTrue(any("negativo interno • ELU" in t[0] and "NEG-V13-rev02-ELU" in t[1] for t in linhas))
                self.assertTrue(any("flecha" in t[0] and "FLECHA-ELS" in t[1] for t in linhas))
                if nivel != "Completa":
                    self.assertTrue(pdf(itens).startswith(b"%PDF"))
        formulario["final/neg_interno/status"] = "Sim, pendente"
        s = texto_memoria(blocos(c,r,r["checks"],meta))
        self.assertNotIn("NEG-V13-rev02-ELU",s)
        self.assertIn("Informar a referência da verificação externa",s)

    def test_a07_mesma_coordenada_inclusive_no_pico(self):
        for x, m in ((1625., 80.), (1625.00000001,25.), (3250.,120.)):
            with self.subTest(x=x), self.assertRaisesRegex(ValueError, "repetida"):
                separar_secoes([(x,m),(3250. if x==3250 else 1625.,m)],3250.,120.)
        with self.assertRaisesRegex(ValueError,"coincidente"):
            separar_secoes([(3250.,91.)],3250.,120.)
        self.assertEqual(separar_secoes([(3250.,120.),(1625.,58.)],3250.,120.), ([(1625.,58.)],True))

    def test_a07_csv_combinacoes_diferentes_sao_independentes(self):
        c = caso()
        regioes = ler_regioes(MODELO+"A;0;3250;6500;120\nB;0;3250;6500;120",c.vao)
        primeira = MODELO_CRITICAS + "A;3250;1625;80\n"
        with self.assertRaisesRegex(ValueError,"repetida"):
            criticas_lote(c,regioes,primeira+"A;3250;1625,00000001;25",70.)
        self.assertEqual(len(criticas_lote(c,regioes,primeira+"B;3250;1625;25",70.)),2)

    def test_a08_quatro_pinos_na_tela_e_na_equacao_do_word(self):
        nome="W 200 × 22,5"
        c=replace(caso(),perfil=perfil_catalogo(nome), vao=6000., passo=250., primeira=125.,
                  x_max=3000., msd=100.05, vsd=80.50, sobre_alma=True)
        r=verifica(c)
        ma=limite_fla(c.perfil,nome,c.fy)
        self.assertEqual(secao_critica(c,r,1000.,80.50,ma),(4,4))
        self.assertEqual(secao_critica(c,r,5000.,80.50,ma),(4,4))
        meta={"Ma_Rd_FLA_kNm":ma, "seções_críticas":[(1000.,80.50)]}
        eq=equacoes(blocos(c,r,r["checks"],meta))
        self.assertEqual((eq["n_p"],eq["n_disp"]),(4,4))
        for delta, esperado in ((-1e-10,4),(0,4),(1e-10,5),(.01,5)):
            self.assertEqual(quantidade_secao(12,80.50+delta,100.05,ma),esperado)

    def test_a08_doze_pinos_csv(self):
        nome="W 310 × 44,5"
        c=replace(caso(), perfil=perfil_catalogo(nome),vao=8000., msd=274.13,
                  pinos_linha=2, afast_transv=80., paralelo=False, emh=57.5, x_max=4000.,
                  passo=305., primeira=100., passo_nervuras=305., fundo_livre=134.)
        reg=ler_regioes(MODELO+"A;0;4000;8000;274,13",c.vao)
        ma=limite_fla(c.perfil,nome,c.fy)
        for momento, req in (("246,90",12),("246,900001",13)):
            row=criticas_lote(c,reg,MODELO_CRITICAS+"A;4000;1900;"+momento,ma)[0]
            self.assertEqual((row["requeridos"],row["disponiveis"]),(req,12))


class Interface(TestCase):
    def setUp(self):
        cap = patch("streamlit.download_button", return_value=False)
        self.botao = cap.start()
        self.addCleanup(cap.stop)
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=50)
        self.rodar()

    def definir(self, grupo, prefixo, valor):
        next(w for w in getattr(self.app,grupo) if w.label.startswith(prefixo)).set_value(valor)

    def rodar(self):
        self.botao.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in self.botao.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def test_a07_bloqueia_conflito_manual_e_permite_corrigir(self):
        self.definir("checkbox","Há cargas concentradas",True)
        self.rodar()
        self.definir("number_input","Número de seções críticas",2)
        self.rodar()
        self.definir("number_input","Seção 2 • momento",25.)
        d=self.rodar()
        self.assertIn("repetida",d["pendente"][0])
        self.assertNotIn("seções_críticas",d)
        self.assertNotEqual(d["situacao"],"ATENDE")
        self.definir("number_input","Seção 2 • x",4750.)
        self.assertEqual(self.rodar()["seções_críticas"],[[1625.,80.],[4750.,25.]])

    def test_a09_reprovacao_de_obra_persiste_ao_trocar_o_vinculo(self):
        next(w for w in self.app.number_input if "/obra/vsd" in str(w.key)).set_value(500.)
        antes=self.rodar()
        self.definir("selectbox","Vínculos da viga",FIXA)
        depois=self.rodar()
        self.assertEqual(depois["construção"],antes["construção"])
        self.assertEqual(depois["situacao"],"REPROVADO")
        self.assertIn("Fase final pendente",depois["pendente"][0])
        self.assertTrue(any("REPROVADO na construção" in v.value for v in self.app.error))
        next(w for w in self.app.number_input if "/obra/vsd" in str(w.key)).set_value(100.)
        self.assertEqual(self.rodar()["situacao"],"PENDENTE")

    def test_a04_reconfirma_valor_salvo_pela_083(self):
        self.definir("checkbox", "Conferir flecha (ELS)", True)
        self.rodar()
        self.definir("radio", "Critério do limite de flecha", "Limite fixo em mm")
        self.rodar()
        self.definir("number_input","Limite aplicável",22.857)
        antigo = self.rodar()
        antigo["versão"] = "0.8.3"
        antigo["formulario"].pop("flecha/parcela")
        self.app.file_uploader[0].upload("antigo.json",json.dumps(antigo).encode(),"application/json")
        self.rodar()
        self.app.button[0].click()
        d = self.rodar()
        self.assertTrue(d["criterio_flecha"]["pendente"])
        self.assertEqual(d["criterio_flecha"]["limite_mm"],22.857)
        self.assertTrue(any("outro limite" in w.value for w in self.app.warning))
        self.definir("number_input","Limite aplicável",15.)
        self.rodar()
        next(b for b in self.app.button if b.label.startswith("Confirmar limite fixo")).click()
        novo = self.rodar()["criterio_flecha"]
        self.assertEqual(novo["limite_mm"],15.)
        self.assertFalse(novo.get("pendente"))
