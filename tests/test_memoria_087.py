"""Fidelidade das coordenadas e da contagem de pinos na memória exportada."""
from dataclasses import replace
from fractions import Fraction
from io import BytesIO
from math import ceil
from unittest import TestCase

from docx import Document

from calculo import secao_critica, verifica
from equacoes import avaliar, secao_lote_governante
from equilibrio import conferir_cortante_obra, conferir_equilibrio
from fases import DIST_SIMPL, TRACIONADA, limite_fla, resistencia_aco
from formatacao import decimal_br
from interacao import MODELO_CRITICAS, criticas_lote, trecho_critico, verificar_lote
from memoria import pdf, word
from test_memorias_082 import NOME, blocos, caso, equacoes, texto_memoria


class Memoria087(TestCase):
    def setUp(self):
        self.c = replace(caso(), vao=12650., x_max=6200.4, passo=305., msd=247.23)
        self.r = verifica(self.c)
        self.ma = limite_fla(self.c.perfil, NOME, self.c.fy)
        regioes = [("LOTE-K7", 0., 6200.4, 12650., 238.)]
        lote = verificar_lote(self.c, regioes)
        locais = criticas_lote(self.c, regioes, MODELO_CRITICAS+"LOTE-K7;6200.4;3000;199", self.ma)
        self.meta = {"Ma_Rd_FLA_kNm":self.ma, "seções_críticas":[(3000.,218.83)],
                     "secoes_criticas_lote":locais, "interacao_lote":lote,
                     "interacao_trechos":self.r["interacao_trechos"], "interacao_lote_critico":lote[0]}
        self.checks = self.r["checks"]+[
            ("Conectores até x = 3.000 mm",*secao_critica(self.c,self.r,3000,218.83,self.ma),"un.","L.4.3.1"),
            ("Seção crítica • LOTE-K7 · x = 3.000,00 mm",3,10,"un.","L.4.3.1")]

    def test_resumo_pico_e_secao_do_lote_em_todos_os_niveis(self):
        self.assertEqual((self.r["ne"], verifica(replace(self.c,x_max=6200.))["ne"]), (21,20))
        for nivel in ("Simplificada", "Detalhada", "Completa"):
            itens = blocos(self.c,self.r,self.checks,self.meta,nivel)
            doc = Document(BytesIO(word(itens)))
            linhas = [[c.text for c in l.cells] for tabela in doc.tables for l in tabela.rows]
            self.assertIn("em x = 6.200,40 mm", next(l[1] for l in linhas if l[0]=="Esforços de cálculo"))
            self.assertIn("0,00 a 6.200,40", [l[1] for l in linhas])
            lote = next(l for l in linhas if l[0].startswith("Seção crítica • LOTE-K7"))
            self.assertEqual(lote[1:3],["3,00","10,00"])
            if nivel!="Completa":
                self.assertTrue(pdf(itens).startswith(b"%PDF"))

    def test_teto_recalculado_pelas_fracoes_do_word(self):
        itens = blocos(self.c,self.r,self.checks,self.meta)
        doc = Document(BytesIO(word(itens)))
        resultados = []
        for eq in doc.element.xpath(".//m:oMath"):
            partes = eq.xpath(".//m:t/text()", namespaces=doc.element.nsmap)
            if partes[:4]!=["n","p"," = ","⌈"] or not partes[4].isdigit():
                continue
            n,mi,a,b,msd,a2,b2,impresso = (Fraction(partes[i].replace(",",".")) for i in (4,7,9,10,12,14,15,18))
            self.assertEqual(a/b, Fraction(212313,1100))
            self.assertEqual(a/b, a2/b2)
            self.assertEqual(ceil(n*(mi-a/b)/(msd-a/b)), impresso)
            resultados.append(impresso)
        self.assertEqual(resultados, [10,3])

    def test_mais_casas_e_lote_com_outro_pico(self):
        self.assertEqual(decimal_br(6200.00125),"6.200,00125")
        regioes = [("B", 0., 4980.003, 12650., 247.23)]
        lote = verificar_lote(self.c,regioes)
        locais = criticas_lote(self.c,regioes,MODELO_CRITICAS+"B;4980.003;8400.001;218.8300001",self.ma)
        self.meta.update(interacao_lote=lote, interacao_lote_critico=lote[0],secoes_criticas_lote=locais)
        itens = blocos(self.c,self.r,self.r["checks"],self.meta)
        self.assertIn("4.980,003",texto_memoria(itens))
        self.assertIn("8.400,001",texto_memoria(itens))
        expr = [f for tipo,f in itens if tipo=="eq" and f.nome=="n_p"][-1]
        self.assertEqual(expr.valores["n_D"],lote[1]["n"])
        self.assertEqual(expr.valores["M_i"],Fraction("218.8300001"))
        self.assertEqual(avaliar(expr.expr,expr.valores),locais[0]["requeridos"])
        self.assertEqual(equacoes(itens)["n_disp"],locais[0]["disponiveis"])
        self.assertAlmostEqual(equacoes(itens)["U_M"],100*self.c.msd/self.r["mrd"])
        extremo = dict(requeridos=1,disponiveis=0)
        self.assertIs(secao_lote_governante([*locais,extremo]),extremo)

    def test_criterio_de_servico_e_zero_oposto(self):
        trecho = trecho_critico("Ramo A",0,6000,8000,4600,18,15)
        meta = dict(criterio_largura_els="Largura de serviço conferida", trechos_criticos=[trecho])
        itens = blocos(self.c,self.r,self.r["checks"],meta,"Simplificada")
        self.assertIn("Largura de serviço conferida",texto_memoria(itens))
        self.assertIn("zero mais próximo fica além do pico",texto_memoria(itens))
        tabela = next(v for tipo,v in itens if tipo=="tbl" and v[0][0]=="Combinação")
        self.assertEqual(tabela[1][0][3:],["0,00","8.000,00","18 / 15"])

    def test_ordenadas_e_metades_do_trecho_em_obra(self):
        c = replace(self.c,vao=12000.,x_max=6000.,nulo_esq=3000.,nulo_dir=9000.,
                    msd=85.,vsd=113.334,largura_por_vao=False)
        r = verifica(c)
        a = dict(esquerdo=dict(msd=255,mista=dict(metodo=DIST_SIMPL,uniforme=True)),
                 direito=dict(msd=255,aco=dict(lb=4800,m2=71.4,mcl=-3.4)))
        t = resistencia_aco(c.perfil,NOME,345,TRACIONADA,lb=1500,m1=-280,m2=-280,mcl=200)
        t.update(titulo="Trecho em obra",mesa="inferior",msd=280)
        t["equilibrio_obra"] = conferir_cortante_obra(t,100.)
        meta = {"equilibrio_elu":conferir_equilibrio(c,a),"resistências_por_trecho":[t]}
        itens = blocos(c,r,r["checks"],meta)
        self.assertIn("Divergente",texto_memoria(itens))
        self.assertIn("-37,4000",texto_memoria(itens))
        self.assertIn("máx(|ΔM|) = 480,000",texto_memoria(itens))
        self.assertAlmostEqual(equacoes(itens)["V_diag_obra"],640)
        t["equilibrio_obra"].update(binario_declarado=True,bloqueia=False)
        itens = blocos(c,r,r["checks"],meta)
        self.assertIn("Binário intermediário declarado",texto_memoria(itens))
        self.assertNotIn("V_diag_obra",equacoes(itens))
