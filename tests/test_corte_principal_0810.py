"""Mesma seção no caso principal e no lote. Reabrir o arquivo não muda o ELU."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import Caso
from catalogos import perfil_catalogo
from cortantes import MINIMO_PRINCIPAL, corte_principal, cortes_lote
from equilibrio import conferir_equilibrio
from interacao import MODELO_CRITICAS, MODELO_CORTE, ler_lote, leituras_lote
from fases import DIST_SIMPL

APP = str(Path(__file__).resolve().parents[1]/"app.py")
VRD = .6*310*5.8*345/1100
LOTE = MODELO_CORTE + "F1;0;2500;6500;160;89"
SECOES = MODELO_CRITICAS + "F1;2500;2375;110"


class Corte(unittest.TestCase):
    def setUp(self):
        self.c = Caso(perfil_catalogo("W 310 × 38,7"), 6500, 345, 30, 27000, 50, 110,
                      200, 200, 134, True, 19, 450, 95, 105, 10, 1, 0, 80, 40, 0,
                      True, None, 160., 89., 2500., True, largura_por_vao=True)

    def test_secante_e_salto(self):
        leituras = [(2375.,110.)]
        for valor in (None,0.,89.,399.999):
            eq = conferir_equilibrio(replace(self.c,vsd=valor),{},leituras)
            self.assertEqual(corte_principal(eq,VRD)[0][1],400.)
            self.assertEqual(eq['v_informado_kN'],valor)
            self.assertFalse(corte_principal(eq,VRD,True))
        for valor in (400.,520.):
            eq = conferir_equilibrio(replace(self.c,vsd=valor),{},leituras)
            self.assertFalse(corte_principal(eq,VRD))

    def test_parabola_da_tabela_nao_admite_binario(self):
        c = replace(self.c,vao=9000.,x_max=4000.,msd=75.,vsd=89.,
                    largura_por_vao=False,nulo_esq=1500.,nulo_dir=6500.)
        apoios = dict(esquerdo=dict(msd=117.,mista=dict(metodo=DIST_SIMPL,uniforme=True)),
                      direito=dict(msd=225.))
        eq = conferir_equilibrio(c,apoios)
        self.assertTrue(eq['bloqueia'])
        self.assertEqual(corte_principal(eq,VRD,True)[0][1],120.)

    def test_independe_da_fla_e_dos_pinos(self):
        r,v,b = ler_lote(LOTE,6500.)
        dados,_,_ = cortes_lote(r,v,b,leituras_lote(r,SECOES),VRD)
        self.assertEqual(dados[0]["comparado_kN"],400.)


class Tela(unittest.TestCase):
    def setUp(self):
        self.saida = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.docs = self.enterContext(patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False))
        self.t = AppTest.from_file(APP,default_timeout=45)
        self.rodar()
        self.rodar(("Momento máximo no meio",False),("Há cargas concentradas",True),
                   ("Momento positivo máximo",160.),("Cortante máximo de cálculo",89.))
        self.rodar(("Distância do apoio esquerdo a M",2500.),("Seção 1 • x",2375.),
                   ("Seção 1 • momento",110.))

    def rodar(self,*pares):
        for rotulo,valor in pares:
            w = next(x for x in self.t if x.type in ("number_input","selectbox","radio","checkbox","text_area")
                     and x.label.startswith(rotulo))
            w.set_value(w.options[valor] if w.type=="selectbox" and isinstance(valor,int) else valor)
        self.saida.reset_mock()
        self.docs.reset_mock()
        self.t.run()
        self.assertFalse(self.t.exception)
        return json.loads(next(x.args[1] for x in self.saida.call_args_list if x.args[0]=="Exportar caso em JSON"))

    def test_tela_e_memorias(self):
        for nivel in ("Simplificada","Detalhada","Completa"):
            d = self.rodar(("Memória de cálculo",nivel))
            self.assertEqual(d["situacao"],"REPROVADO")
            self.assertEqual(d["critério_ELU_viga"],MINIMO_PRINCIPAL)
            self.assertAlmostEqual(d["utilização_ELU_viga"],400/VRD)
            doc = next(x.args[1]() for x in self.docs.call_args_list if "Word" in x.args[0])
            self.assertIn(MINIMO_PRINCIPAL," ".join(p.text for p in Document(BytesIO(doc)).paragraphs))
            if nivel!="Completa":
                self.assertTrue(next(x.args[1]() for x in self.docs.call_args_list if "PDF" in x.args[0]).startswith(b"%PDF"))
        d = self.rodar(("Há momento externo aplicado",True))
        self.assertNotEqual(d["critério_ELU_viga"],MINIMO_PRINCIPAL)
        self.assertIn("binario",d["excecoes_conferidas"])
        self.assertNotEqual(d["situacao"],"ATENDE")
        d = self.rodar(("Cortante máximo de cálculo",380.))
        self.assertNotIn("binario",d["excecoes_conferidas"])
        d = self.rodar(("Há momento externo aplicado",True))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertAlmostEqual(d["utilização_ELU_viga"],380/VRD)

    def test_estudo_e_dados_incompletos(self):
        d = self.rodar(("Critério de fechamento","Estudo • avaliar interação parcial"))
        self.assertAlmostEqual(d["utilização_ELU_viga"],400/VRD)
        self.rodar(("Regiões positivas",LOTE))
        d = self.rodar(("Seções críticas do lote",SECOES),("Fornecedor",1))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual(d["cortantes_lote"][0]["comparado_kN"],400.)
        self.assertEqual(d["cortante_final_parcial"][1][1],400.)
