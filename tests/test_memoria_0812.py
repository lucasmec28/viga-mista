"""Conferência da lista adotada, da revisão JSON e do teto na tela."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
from math import ceil, nextafter
from pathlib import Path
import shutil
import subprocess
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import verifica
from memoria import contagem_pinos, lista_estacoes, pdf, revisoes_json, word
from test_memorias_082 import blocos, caso


class Memoria0812(TestCase):
    def test_quociente_e_teto_reproduziveis(self):
        for f,q,n in [(918.6557142857143,76.55275898634928,13),
                      (nextafter(20,0),10,2), (20,10,2), (nextafter(20,21),10,3)]:
            a,b,explicacao = contagem_pinos(f,q)
            def ler(valor):
                return Fraction(valor.replace(".","").replace(",","."))
            self.assertEqual(ceil(ler(a)/ler(b)),n)
            self.assertIn(f"exige {n} pinos",explicacao)
            if f!=20:
                self.assertIn("≈",explicacao)
                quociente = ler(explicacao.split("≈ ")[1].split(". ")[0])
                self.assertEqual(ceil(quociente),n)
                self.assertNotEqual(quociente.denominator,1)

    def test_coordenadas_e_desvios_nas_memorias_e_nos_dois_json(self):
        c = replace(caso(), paralelo=False, passo=305., passo_nervuras=305.,
                    fundo_livre=90., topo_livre=130., bf_nervura=110., largura_mh_real=110.,
                    desvio_stud=10., emh=35.5,
                    estacoes_reais=(100.,405.,710.,1015.,1320.,1625.,1930.05,2235.,2540.0001))
        r = verifica(c)
        desvios = [0.]*6+[10.,1.5,0.]
        textos = ["caso com referência confidencial", "consulta com referência confidencial"]
        meta = dict(desvios_estacoes_mm=desvios,revisoes_json=revisoes_json(*textos),
                    posição_stud={"w":110.,"eixo":10.})
        esperados = lista_estacoes(r["posicoes"],desvios)
        self.assertEqual(esperados[-3:],["1.930,05 (10)","2.235 (1,5)","2.540,0001 (0)"])
        for nivel in ("Simplificada","Detalhada","Completa"):
            itens = blocos(c,r,r["checks"],meta,nivel)
            doc = Document(BytesIO(word(itens)))
            saidas = [" ".join(p.text for p in doc.paragraphs)]
            if nivel=="Completa":
                self.assertIn("em x = 1930,05 mm",saidas[0])
            if nivel!="Completa":
                dados = pdf(itens)
                self.assertTrue(dados.startswith(b"%PDF"))
                if shutil.which("pdftotext"):
                    saidas.append(subprocess.check_output(["pdftotext","-","-"],input=dados).decode())
            for saida in saidas:
                for esperado in esperados:
                    self.assertIn(esperado,saida)
                for original in textos:
                    self.assertIn(sha256(original.encode()).hexdigest(),saida)
                self.assertNotIn("confidencial",saida)
        self.assertEqual(len(revisoes_json(None,textos[1])),1)

    def test_tela_e_word_completo_entre_duas_revisoes(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60).run()
        self.assertFalse(app.exception)
        for rotulo,valor in (("Vão da viga",7300.), ("Momento positivo máximo",184.7),
                             ("Cortante máximo",136.3), ("Eixo a eixo até a viga • esquerdo",840.6),
                             ("Eixo a eixo até a viga • direito",840.6)):
            next(w for w in app.number_input if w.label.startswith(rotulo)).set_value(valor)
        next(w for w in app.radio if w.label=="Memória de cálculo").set_value("Completa")
        saidas = []
        for indice in (6,7):
            xs = [100+305*i+(.05 if i==indice else 0) for i in range(24)]
            next(w for w in app.text_area if w.label.startswith("Posições das estações")).set_value(" ".join(map(str,xs)))
            with patch("streamlit.download_button",return_value=False) as baixar, \
                 patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False) as documento:
                app.run()
                self.assertFalse(app.exception)
                dados = next(t.args[1] for t in baixar.call_args_list if t.args[0]=="Exportar caso em JSON")
                gerar = next(t.args[1] for t in documento.call_args_list if t.args[0]=="Baixar memória em Word")
                doc = Document(BytesIO(gerar()))
            texto = " ".join(p.text for p in doc.paragraphs)
            self.assertIn(sha256(dados.encode()).hexdigest(),texto)
            self.assertEqual(json.loads(dados)["estações_mm"],xs)
            self.assertIn(" · ".join(lista_estacoes(xs)[0:8]),texto)
            self.assertTrue(any("Fhd/QRd ≈ 12,000295" in p.value and "13 pinos" in p.value for p in app.markdown))
            self.assertEqual(next(w.value for w in app.metric if w.label=="QRd por pino"),"76,55276 kN")
            saidas.append(texto)
        self.assertNotEqual(*saidas)
