"""D02–D04. Contagem, folga e limiares recuperáveis nas memórias e desenhos."""
from dataclasses import replace
from fractions import Fraction
from io import BytesIO
from math import ceil, nextafter
from pathlib import Path
from unittest import TestCase

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import folgas_pino, largura_meia_altura, verifica
from fases import DIST_SIMPL, negativo_misto
from memoria import forcas_contagem, pdf, word
from test_figuras_082 import desenho
from test_memorias_082 import NOME, blocos, caso, texto_memoria


def numero(s):
    return Fraction(s.replace(".", "").replace(",", "."))


def teto_word(itens, indice):
    """Ler a fração já gravada no documento, sem chamar o avaliador de fórmulas."""
    doc = Document(BytesIO(word(itens)))
    for eq in doc.element.xpath(".//m:oMath"):
        partes = eq.xpath(".//m:t/text()", namespaces=doc.element.nsmap)
        if partes[:4] == ["n", indice, " = ", "⌈"] and partes[4][0].isdigit():
            return ceil(numero(partes[4])/numero(partes[5])), int(partes[8])
    raise AssertionError("Fração numérica ausente no Word")


class Precisao088(TestCase):
    def test_fracoes_do_word_e_criterio_de_interacao_nas_memorias(self):
        for vao, eixos, altura, n in ((9150,907.1,119.5,16), (7320,914.17,105.17,13)):
            c = replace(caso(), vao=vao, x_max=vao/2, altura_laje=altura, escorada=True,
                        largura_esq=eixos/2, largura_dir=eixos/2, passo=305, paralelo=False,
                        emh=55, msd=159.81, vsd=140.43)
            r = verifica(c)
            self.assertEqual((r["ne"],r["nd"],r["n_integral"]), (n-1,n-1,n))
            for nivel in ("Simplificada", "Detalhada", "Completa"):
                meta = dict(interacao_trechos=r["interacao_trechos"], modo_fechamento="Completa")
                itens = blocos(c,r,r["checks"],meta,nivel)
                self.assertIn("A interação completa não foi atingida", texto_memoria(itens))
                linhas = next(t[1] for k,t in itens if k == "tbl" and t[0][0] == "Critério")
                self.assertEqual(next(l[-1] for l in linhas if l[0].startswith("Grau mínimo")), "Reprovado")
                if nivel == "Completa":
                    self.assertEqual(teto_word(itens,"int"), (n,n))
                    self.assertIn("Interação parcial no caso principal",texto_memoria(itens))
                else:
                    self.assertTrue(pdf(itens).startswith(b"%PDF"))

    def test_teto_apoio_negativo_com_erro_de_arredondamento_nos_dois_sentidos(self):
        c = replace(caso(), nulo_esq=1100, nulo_dir=5400, largura_por_vao=False)
        r = verifica(c)
        for area in (352.14271,528.21402):
            t = negativo_misto(c,r,NOME,"esquerdo",area,500,30,DIST_SIMPL,cdist=1.3)
            self.assertEqual(t["exigidos"],3)
            self.assertNotEqual(ceil(float(f"{t['ts']:.7g}")/float(f"{r['q']:.7g}")),3)
            meta = {"resistências_por_trecho":[dict(t,titulo="Apoio esquerdo",mesa="inferior")]}
            self.assertEqual(teto_word(blocos(c,r,r["checks"],meta),"req"), (3,3))

    def test_casas_adicionais_na_detalhada(self):
        for f,q,n in ((200,100,2), (200.00000001,100,3), (1148.29137,76.55275898634928,15)):
            a,b = forcas_contagem(f,q)
            self.assertEqual(ceil(numero(a)/numero(b)),n)
        self.assertEqual(forcas_contagem(200,100),("200,00","100,00"))

    def test_folga_na_cota_no_word_e_no_texto_comum_ao_pdf(self):
        for fundo,esperado,rp in ((89.99,"49,9975","0,60"), (90,"50,00","0,75"),
                                   (90.01,"50,0025","0,75"),
                                   (nextafter(90,0),"49,9999999999999975","0,60")):
            w = largura_meia_altura(fundo,148)
            emh = folgas_pino(w,19)[0]
            c = replace(caso(), paralelo=False, emh=emh, bf_nervura=w, fundo_livre=fundo,
                        topo_livre=148, largura_mh_real=w, desvio_stud=0, passo=305)
            r = verifica(c)
            textos = desenho(c)[1]
            self.assertIn("eₘₕ "+("50,0" if fundo==90 else esperado), textos)
            if fundo==89.99:
                self.assertIn("Abertura em hF/2 = 118,995", textos)
            dado = f"eₘₕ = {esperado} mm · Rp = {rp}"
            for nivel in ("Simplificada", "Detalhada", "Completa"):
                itens = blocos(c,r,r["checks"],{"posição_stud":dict(w=w,eixo=0)},nivel)
                self.assertIn(dado, texto_memoria(itens))
                if nivel=="Completa":
                    doc = Document(BytesIO(word(itens)))
                    self.assertTrue(any(dado in row.cells[1].text for row in doc.tables[0].rows))
                else:
                    self.assertTrue(pdf(itens).startswith(b"%PDF"))

    def test_minimo_de_estudo_no_quadro_das_memorias(self):
        base = replace(caso(), exige_completa=False, vao=12000, x_max=6000, altura_laje=125,
                       largura_esq=900, largura_dir=900, primeira=200, passo=400, escorada=True)
        for m,alvo in ((320,"15 / 12"), (500,"15 / —")):
            c = replace(base,msd=m)
            r = verifica(c)
            for nivel in ("Simplificada", "Detalhada", "Completa"):
                itens = blocos(c,r,r["checks"],dict(interacao_trechos=r["interacao_trechos"]),nivel)
                tabela = next(t for k,t in itens if k=="tbl" and t[0][0]=="Combinação / lado")
                self.assertEqual([l[2] for l in tabela[1]],[alvo,alvo])
                self.assertIn("Interação atual",tabela[0])

    def test_folga_na_interface(self):
        a = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=40).run()
        next(v for v in a.selectbox if v.label.startswith("Largura da nervura bF")).select(
            "Calcular pelas cotas do trapézio").run()
        next(v for v in a.number_input if v.label.startswith("Largura livre no fundo")).set_value(89.99)
        next(v for v in a.number_input if v.label.startswith("Largura livre no topo")).set_value(148.).run()
        self.assertFalse(a.exception)
        self.assertTrue(any("eₘₕ adotado = 49,9975 mm" in t.value for t in a.markdown))
        self.assertTrue(any("Rp = 0,60" in t.value for t in a.caption))
