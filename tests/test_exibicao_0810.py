"""Precisão dos resumos na interface e nas memórias de cálculo."""
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from formatacao import faixa_tributaria_br
from memoria import conteudo, pdf, word


APP = str(Path(__file__).resolve().parents[1] / "app.py")


class Exibicao0810(TestCase):
    def test_soma_de_meias_faixas(self):
        self.assertEqual(faixa_tributaria_br(.8125, .8125), "0,8125 + 0,8125 = 1,625 m")
        self.assertEqual(faixa_tributaria_br(0., 1.2), "0,000 + 1,200 = 1,200 m")
        self.assertEqual(faixa_tributaria_br(.61005, .30001), "0,61005 + 0,30001 = 0,91006 m")

    def test_faixa_na_tela_e_na_memoria(self):
        with patch("memoria.conteudo", wraps=conteudo) as saida:
            app = AppTest.from_file(APP, default_timeout=120).run()
            next(w for w in app.checkbox if w.label.startswith("Inserir cargas por área")).check().run()
            next(w for w in app.number_input if w.label.startswith("Operação • Sobrecarga")).set_value(3.).run()
            self.assertFalse(app.exception)
            esperado = "0,8125 + 0,8125 = 1,625 m"
            self.assertTrue(any(esperado in p.value for p in app.markdown))
            for nivel in ("Simplificada", "Detalhada", "Completa"):
                with self.subTest(nivel=nivel):
                    blocos = conteudo(*saida.call_args.args[:-1], nivel)
                    self.assertTrue(any(esperado in t for tipo, t in blocos if tipo == "p"))
                    doc = Document(BytesIO(word(blocos)))
                    self.assertTrue(any(esperado in p.text for p in doc.paragraphs))
                    if nivel != "Completa":
                        self.assertTrue(pdf(blocos).startswith(b"%PDF"))

    def test_flechas_distintas_em_torno_de_l_sobre_350(self):
        app = AppTest.from_file(APP, default_timeout=120).run()
        next(w for w in app.number_input if w.label.startswith("Vão da viga")).set_value(7150.)
        next(w for w in app.checkbox if w.label == "Conferir flecha (ELS)").check().run()
        for momento, flecha, estado in ((65.83, "20,427", "ATENDE"), (65.84, "20,430", "NÃO ATENDE")):
            with self.subTest(momento=momento):
                campo = next(w for w in app.number_input
                             if w.label.startswith("M de carga uniforme em todo o vão · Pré"))
                campo.set_value(momento).run()
                self.assertFalse(app.exception)
                texto = next(p.value for p in app.markdown if "Flecha calculada =" in p.value)
                self.assertEqual(texto.replace("**", ""),
                                 f"Flecha calculada = {flecha} mm · limite = 20,429 mm · {estado}")
                tabela = next(t.value for t in app.dataframe if "Verificação" in t.value.columns)
                linha = tabela[tabela["Verificação"] == "Flecha calculada por fases"].iloc[0]
                self.assertEqual(linha["Solicitante ou requerido"], flecha)
                self.assertEqual(linha["Resistente ou disponível"], "20,429")
                self.assertEqual(linha["Resultado"].upper(), estado)
