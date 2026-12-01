from dataclasses import replace
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from streamlit.testing.v1 import AppTest

from calculo import verifica, secao_critica, costura_transversal
from equacoes import avaliar, desenvolvimento
from memoria import word
from test_calculo import referencia


class EquacoesDaMemoria(TestCase):
    def conferir(self, caso, resultado, checks, meta):
        blocos = desenvolvimento(caso, resultado, checks, meta)
        formulas = [valor for tipo, valor in blocos if tipo == "eq"]
        for indice, duracao in enumerate(("curta", "longa")):
            for simbolo, atributo in (("I_ef", "ief"), ("W_ef", "wef"), ("y", "ln")):
                valores = [eq.resultado for eq in formulas if eq.nome == simbolo]
                self.assertAlmostEqual(valores[indice], getattr(resultado[duracao], atributo), delta=1e-5)
        por_nome = {eq.nome: eq.resultado for eq in formulas}
        for nome, chave in (("M_Rd", "mrd"), ("V_Rd", "vrd"), ("η_mín", "eta_min"),
                            ("a", "bloco"), ("n_total", "n_total"), ("Q_Rd", "q"), ("b", "b")):
            self.assertAlmostEqual(por_nome[nome], resultado[chave], places=8)
        criterios = [valor for tipo, valor in blocos if tipo == "criterio"]
        self.assertEqual(len(criterios), len(checks))
        for nome, ref, a, b, valores, solicitado, disponivel, unidade in criterios:
            with self.subTest(verificacao=nome):
                self.assertAlmostEqual(avaliar(a, valores), solicitado, places=8)
                self.assertAlmostEqual(avaliar(b, valores), disponivel, places=8)
        return formulas

    def test_equilibrio_rigidez_e_criterios(self):
        for ajustes in ({}, {"passo": 100, "primeira": 50}, {"largura_dir": 0, "largura_esq": 140},
                        {"paralelo": True, "pinos_linha": 2, "afast_transv": 80},
                        {"altura_laje": 430, "ec": 90000, "fck": 55, "escorada": True},
                        {"msd": 600, "altura_pino": 145}):
            with self.subTest(ajustes=ajustes):
                caso = replace(referencia(), **ajustes)
                resultado = verifica(caso)
                self.conferir(caso, resultado, resultado["checks"], {})

    def test_costura_e_duas_secoes_criticas(self):
        caso = referencia()
        resultado = verifica(caso)
        secoes = [(1300, 280), (8000, 80)]
        meta = {"costura": {"At_mm2_m": 75, "fy_MPa": 600, "densidade_kg_m3": 2400},
                "seções_críticas": secoes, "Ma_Rd_FLA_kNm": 120}
        checks = resultado["checks"] + costura_transversal(caso, resultado, 75, 600, 2400)
        for x, m in secoes:
            checks.append((f"Conectores até x = {x}", *secao_critica(caso, resultado, x, m, 120), "un.", "L.4.3.1"))
        formulas = self.conferir(caso, resultado, checks, meta)
        self.assertEqual([eq.resultado for eq in formulas if eq.nome == "n_p"], [14, 0])
        self.assertEqual([eq.resultado for eq in formulas if eq.nome == "n_disp"], [4, 3])

    def test_word_e_selecao_no_streamlit(self):
        from unittest.mock import patch
        from memoria import conteudo
        app_py = Path(__file__).resolve().parents[1] / "app.py"
        with patch("memoria.conteudo", wraps=conteudo) as exportacao:
            app = AppTest.from_file(str(app_py), default_timeout=25).run()
            for nivel in ("Simplificada", "Detalhada", "Completa"):
                next(w for w in app.radio if w.label == "Memória de cálculo").set_value(nivel).run()
                self.assertFalse(app.exception)
                self.assertIn("Baixar memória em Word", [b.label for b in app.get("download_button")])
                args = exportacao.call_args.args
                relatorio = BytesIO(word(conteudo(*args)))
                doc = Document(relatorio)
                self.assertEqual(doc.styles["Normal"].font.name, "Times New Roman")
                self.assertEqual(doc.styles["Normal"].font.size.pt, 12)
                for tabela in doc.tables:
                    for linha in tabela.rows:
                        for celula in linha.cells:
                            for p in celula.paragraphs:
                                for run in p.runs:
                                    self.assertEqual(run.font.size.pt, 10)
                                    self.assertEqual(run.font.name, "Times New Roman")
                self.assertEqual(len(doc.inline_shapes), 1 if nivel == "Simplificada" else 3)
                self.assertEqual(bool(doc.element.findall(".//" + qn("m:f"))), nivel == "Completa")
                if nivel == "Completa":
                    self.assertTrue(doc.element.findall(".//" + qn("m:rad")))
                    self.assertGreater(len(doc.element.findall(".//" + qn("m:oMath"))), 100)
                self.assertIsNone(ZipFile(relatorio).testzip())
