"""Lote ELU, esforços já disponíveis e reabertura de arquivos sintéticos."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from cortantes import cortes_lote, resumo_cortes
from interacao import MODELO, MODELO_CORTE, MODELO_BINARIO, ler_lote
from fechamento import situacao

C2 = "C2;0;900;6500;350"
VRD = .60 * 310 * 5.8 * 345 / 1.1 / 1000
APP = str(Path(__file__).resolve().parents[1] / "app.py")


def conferir(csv, secoes=()):
    return cortes_lote(*ler_lote(csv,6500.),secoes,VRD)


class Cortantes(unittest.TestCase):
    def test_csv_antigo_com_e_sem_reprovacao(self):
        for pico,status in ((900,"REPROVADO"),(3250,"PENDENTE"),(5600,"REPROVADO")):
            dados,q,f = conferir(MODELO + f"C2;0;{pico};6500;350")
            self.assertEqual(situacao(q,f,[]),status)
            self.assertIn("vsd_kN",f[0])
            self.assertAlmostEqual(dados[0]["comparado_kN"],350000/min(pico,6500-pico))

    def test_maximo_real_sem_misturar_combinacoes(self):
        dados,q,f = conferir(MODELO_CORTE+"A;0;1000;3000;130;160\nB;0;4000;6500;200;340")
        self.assertFalse(f)
        self.assertEqual(q[0][1],340.)
        self.assertIn("• B",q[0][0])
        self.assertEqual(situacao(q,f,[]),"REPROVADO")
        self.assertIn("2 de 2",resumo_cortes(dados))

    def test_saltos_nao_dispensam_cortante_ou_outras_regioes(self):
        for v,status in ((380,"REPROVADO"),(200,"ATENDE"),("","PENDENTE")):
            dados,q,f = conferir(MODELO_BINARIO + C2 + f";{v};sim")
            self.assertEqual(situacao(q,f,[]),status)
            self.assertIsNone(dados[0]["secante"])
        dados,q,f = conferir(MODELO_BINARIO+"A;0;100;3000;150;200;sim\nA;3000;3100;6500;150;200;não")
        self.assertEqual(dados[0]["secante"]["inicio_mm"],3000)
        self.assertTrue(dados[0]["excede_vrd"])

    def test_incompatibilidade_e_posicoes_intermediarias(self):
        sec = dict(combinacao="B",pico_mm=3250.,secao_mm=3200.,msd_kNm=100.)
        dados,q,f = conferir(MODELO_CORTE + "B;0;3250;6500;220;180",[sec])
        self.assertTrue(dados[0]["incompativel"])
        self.assertEqual(q[0][1],2400.)
        self.assertIn("3.200",f[0])
        for v,st in ((50,"PENDENTE"),(60,"ATENDE"),(390,"REPROVADO")):
            _,q,f = conferir(MODELO_CORTE + f"B;0;3250;6500;195;{v}")
            self.assertEqual(situacao(q,f,[]),st)

    def test_rejeitar_linhas_ambiguas_e_nao_finitas(self):
        for linha in (MODELO_CORTE+"A;0;900;2000;50;120\nA;3000;4000;6000;30;119",
                      MODELO_BINARIO+C2+";100;talvez", MODELO+C2+";300",
                      MODELO+"A;0;1e-300;6000;300",
                      *(MODELO_CORTE+C2+";"+v for v in ("-20","inf","NaN","1e309"))):
            with self.subTest(linha=linha), self.assertRaises(ValueError):
                conferir(linha)


class Interface(unittest.TestCase):
    def setUp(self):
        self.out = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.mem = self.enterContext(patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False))
        self.at = AppTest.from_file(APP,default_timeout=40)
        self.rodar()

    def rodar(self,*pares):
        for prefixo,v in pares:
            w = next(w for w in self.at if w.type in ("number_input","checkbox","selectbox","text_area","radio")
                     and w.label.startswith(prefixo))
            w.set_value(w.options[v] if w.type=="selectbox" and isinstance(v,int) else v)
        self.out.reset_mock()
        self.mem.reset_mock()
        self.at.run()
        self.assertFalse(self.at.exception)
        return json.loads(next(x.args[1] for x in self.out.call_args_list if x.args[0]=="Exportar caso em JSON"))

    def test_fu_ausente_conserva_o_cortante_que_reprova(self):
        d=self.rodar(("Cortante máximo",380.),("Fornecedor",1))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertTrue(any("cortante após a cura" in msg.value for msg in self.at.error))
        self.assertAlmostEqual(d["cortante_final_parcial"][0][2],VRD)
        self.assertEqual(self.rodar(("Cortante máximo",90.))["situacao"],"PENDENTE")
        d=self.rodar(("Regiões positivas",MODELO+C2))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertTrue(d["cortantes_lote"][0]["excede_vrd"])

    def test_resultado_governante_e_documentos(self):
        self.rodar(("Nervuras em relação","Paralelas"),("Pinos por estação",1),("Primeira estação",30.),
                   ("Regiões positivas",MODELO+C2))
        self.rodar(("Espaçamento longitudinal (mm)",80.))
        for nivel in ("Simplificada","Detalhada","Completa"):
            d=self.rodar(("Memória de cálculo",nivel))
            self.assertEqual(d["situacao"],"REPROVADO")
            self.assertIn("Cortante mínimo do lote • C2",d["critério_ELU_viga"])
            self.assertAlmostEqual(d["utilização_ELU_viga"],350/.9/VRD)
            doc=next(x.args[1] for x in self.mem.call_args_list if x.args[0]=="Baixar memória em Word")
            txt=" ".join(p.text for p in Document(BytesIO(doc())).paragraphs)
            self.assertIn("Cortante mínimo do lote • C2",txt)
            self.assertIn("0 de 1",txt)
            self.assertIn("flexão negativa e o ELS",txt)
            if nivel!="Completa":
                pdf=next(x.args[1] for x in self.mem.call_args_list if x.args[0]=="Baixar memória em PDF")
                self.assertTrue(pdf().startswith(b"%PDF"))
        d=self.rodar(("Regiões positivas",MODELO_CORTE+C2+";395"))
        self.assertAlmostEqual(d["utilização_ELU_viga"],395/VRD)
        self.assertFalse(d["cortantes_lote"][0]["incompativel"])
        self.assertEqual(d["situacao"],"REPROVADO")

    def test_cb_de_versao_anterior_abre_com_origem_pendente(self):
        from fases import CENTRO
        self.at.number_input(key="vm/0/obra/positivo/0/msd/kN·m").set_value(25.)
        self.rodar()
        self.at.selectbox(key="vm/0/obra/positivo/0/estabilidade").select(CENTRO)
        self.rodar()
        self.at.number_input(key="vm/0/obra/positivo/0/lb").set_value(2000.)
        self.at.number_input(key="vm/0/obra/positivo/0/cb").set_value(1.5)
        d=self.rodar()
        chave="obra/positivo/0/ref_cb"
        self.assertEqual(d["formulario"].pop(chave),"")
        d["versão"]="0.8.8"
        self.at.file_uploader[0].upload("antes.json",json.dumps(d).encode(),"application/json")
        self.rodar()
        next(x for x in self.at.button if x.label=="Importar caso").click()
        novo=self.rodar()
        self.assertFalse(any("preservado" in msg.value for msg in self.at.error))
        self.assertEqual(novo["formulario"][chave],"")
        self.assertTrue(any("origem de Cb" in aviso for aviso in novo["pendente"]))
