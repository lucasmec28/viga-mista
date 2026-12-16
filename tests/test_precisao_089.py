"""E07 e E08. Dados de reprodução da memória e limite da flexão no Estudo."""
import ast
import json
from dataclasses import replace
from io import BytesIO
from math import ceil
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn
from streamlit.testing.v1 import AppTest

from calculo import Perfil, minimo_estudo, verifica
from equacoes import inserir_criterio, nota_limite
from fechamento import situacao
from memoria import pdf, word
from test_memorias_082 import blocos, caso


class Precisao089(TestCase):
    def test_fck_do_quadro_reproduz_o_numero_de_pinos(self):
        c = replace(caso(), fck=29.80, largura_esq=701.5, largura_dir=701.5)
        r = verifica(c)

        def contar(fck):
            return ceil(min(4970*345/1.1, .85*fck*1403*60/1.4)/(1000*r["q"]))

        self.assertEqual((contar(29.8), contar(30), r["n_integral"]), (20, 21, 20))
        for nivel in ("Simplificada", "Detalhada", "Completa"):
            with self.subTest(nivel=nivel):
                itens = blocos(c, r, r["checks"], {}, nivel)
                doc = Document(BytesIO(word(itens)))
                linhas = [row.cells[1].text for t in doc.tables for row in t.rows
                          if row.cells[0].text in ("Laje e concreto", "Aço e concreto")]
                self.assertEqual(len(linhas), 2 if nivel == "Completa" else 1)
                for texto in linhas:
                    self.assertIn("fck = 29,80 MPa", texto)
                    fck = texto.split("fck = ")[1].split()[0]
                    self.assertEqual(contar(float(fck.replace(",", "."))), r["n_integral"])
                if nivel != "Completa":
                    # O PDF e o Word recebem o mesmo quadro de entradas.
                    self.assertTrue(pdf(itens).startswith(b"%PDF"))

    def test_materiais_preservam_decimais_no_quadro_e_nas_equacoes_do_word(self):
        c = replace(caso(), fck=29.812345, ec=27000.125, fu_pino=450.12345)
        r = verifica(c)
        doc = Document(BytesIO(word(blocos(c, r, r["checks"], {}))))
        texto = " ".join(row.cells[1].text for t in doc.tables for row in t.rows)
        numeros = {e.text for e in doc.element.iter(qn("m:t"))}
        for nome, valor in (("fck","29,812345"), ("Ec","27.000,125"), ("fu","450,12345")):
            self.assertGreaterEqual(texto.count(f"{nome} = {valor} MPa"), 2)
            self.assertIn(valor.replace(".", ""), numeros)

    def test_origem_do_ec_nao_arredonda_fck_recebido(self):
        tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=40).run()
        with patch("streamlit.download_button", return_value=False) as baixar:
            next(v for v in tela.number_input if v.label.startswith("fck (MPa)")).set_value(29.812345)
            next(v for v in tela.number_input if v.label.startswith("Módulo do concreto Ec")).set_value(10000.125)
            tela.run()
            self.assertFalse(tela.exception)
            dados = json.loads(next(v.args[1] for v in baixar.call_args_list if v.args[0]=="Exportar caso em JSON"))
            mat = dados["materiais"]
            self.assertIn("29,812345 MPa",mat["origem_ec"])
            self.assertIn("Ec de 10.000,125 MPa",mat["orientacoes"][0])

    def test_igualdade_na_flexao_do_estudo_e_controles_dos_dois_lados(self):
        c = replace(caso(), perfil=Perfil.soldado(380,200,200,10,10,8),
                    vao=12200, x_max=6100, fy=275, fck=28, ec=25187, escorada=True,
                    largura_esq=500, largura_dir=500, paralelo=False, emh=57.5,
                    altura_pino=90, sobre_alma=True, passo=305, primeira=152.5,
                    passo_fix_forma=None, vsd=330, exige_completa=False)
        # Equilíbrio da seção na interação completa, em N e mm.
        mrd = (250*(6880*190 - 1400*7) + 1020000*80)/1e6
        self.assertEqual(mrd, 405.95)
        for m, minimo, estado in ((405.94, 14, "ATENDE"), (405.95, 14, "ATENDE"),
                                  (405.96, None, "REPROVADO")):
            with self.subTest(msd=m):
                r = verifica(replace(c, msd=m))
                self.assertAlmostEqual(r["mrd"], mrd)
                self.assertEqual(situacao(r["checks"], [], []), estado)
                self.assertEqual([t["n_estudo"] for t in r["interacao_trechos"]], [minimo]*2)
        for n, estado in ((13, "REPROVADO"), (14, "ATENDE")):
            r = verifica(replace(c, msd=mrd, passo=6100/n, primeira=3050/n))
            self.assertEqual((r["ne"], r["nd"]), (n, n))
            self.assertEqual(situacao(r["checks"], [], []), estado)

    def test_tolerancia_da_flexao_nao_altera_o_teto_da_interacao(self):
        c = replace(caso(), msd=120)
        # O décimo quarto pino basta para o momento, mas falta força.
        self.assertEqual(minimo_estudo(c, .01, .14000000000001, 15,
                                       lambda n: (0, 120-1e-12, 1)), 15)
        self.assertIsNone(minimo_estudo(c, .01, .14, 14, lambda n: (0, 120-1e-8, 1)))

    def test_relacao_numerica_na_equacao_e_no_parecer_do_word(self):
        a, b = (ast.parse(nome, mode="eval").body for nome in ("S_d","R_d"))
        for s, d, unidade, sinal in ((405.94,405.95,"kN·m","≤"),
                                     (405.95,405.94999999999993,"kN·m","≈"),
                                     (405.96,405.95,"kN·m",">"),
                                     (1,1-1e-13,"fração",">")):
            with self.subTest(s=s):
                doc = Document()
                inserir_criterio(doc,("Teste","",a,b,dict(S_d=s,R_d=d),s,d,unidade))
                formula = list(doc.element.iter(qn("m:oMath")))[-1]
                self.assertIn(" "+sinal+" ",[v.text for v in formula.iter(qn("m:t"))])
                self.assertIn(" "+sinal+" ",doc.paragraphs[-1].text)
                self.assertEqual(doc.paragraphs[-1].text.startswith("APROVADO"), sinal!=">")
                self.assertEqual(bool(nota_limite([("Teste",s,d,unidade,"")])), sinal=="≈")
