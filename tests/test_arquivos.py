from dataclasses import asdict,replace
import json
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
import streamlit as st

from docx import Document
from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, ler_caso
from calculo import verifica
from fechamento import MODO, ESTUDO
from figuras import secao, longitudinal
from memoria import conteudo, pdf, word
from test_calculo import referencia

APP=Path(__file__).resolve().parents[1]/"app.py"


class Arquivos(unittest.TestCase):
    def test_importa_recalcula_edita_e_reverte(self):
        app=AppTest.from_file(str(APP),default_timeout=25).run()
        next(v for v in app.selectbox if v.label==MODO).select(ESTUDO).run()
        f=app.session_state["ultimo_formulario"].copy()
        f["msdkN·m"]=1000.0
        f["Identificação da viga ou combinação"]="Viga importada"
        def importar(campos):
            payload=json.dumps({"formato":FORMATO,"formulario":campos,"verificações":[{"Resultado":"Aprovado"}]}).encode()
            app.file_uploader[0].upload("caso.json",payload,"application/json").run()
            app.button[0].click().run()
            self.assertFalse(app.exception)
        importar(f)
        self.assertEqual(app.session_state["ultimo_formulario"],f)
        self.assertIn("REPROVADO",app.error[0].value)
        next(x for x in app.number_input if x.label.startswith("Momento positivo máximo")).set_value(50.0).run()
        self.assertFalse(app.error)
        self.assertTrue(any("PENDENTE" in w.value for w in app.warning))
        anterior=app.session_state["ultimo_formulario"].copy()
        importar({**f,"Pinos por estação transversal":7})
        self.assertEqual(app.session_state["ultimo_formulario"],anterior)
        self.assertIn("preservado",app.error[0].value)

    def test_json_exportado_reabre_opcoes_e_unidades(self):
        with patch("streamlit.download_button", wraps=st.download_button) as download:
            app=AppTest.from_file(str(APP),default_timeout=25).run()
            next(v for v in app.radio if v.label=="Unidade dos momentos").set_value("kgf·m").run()
            next(v for v in app.checkbox if v.label=="Inserir momentos de serviço por fase").check().run()
            next(v for v in app.number_input if v.label.startswith("Pós-cura de curta")).set_value(1200.0).run()
            next(v for v in app.checkbox if v.label.startswith("Conferir flecha")).check().run()
            next(v for v in app.radio if v.label=="Como verificar a flecha").set_value("Informar flecha relativa do Robot").run()
            next(v for v in app.number_input if v.label.startswith("Flecha relativa compatível")).set_value(9.2).run()
            caso=download.call_args.args[1]
            antigo=app.session_state["ultimo_formulario"].copy()
            app=AppTest.from_file(str(APP),default_timeout=25).run()
            app.file_uploader[0].upload("exportado.json",caso.encode(),"application/json").run()
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["ultimo_formulario"],antigo)
            self.assertEqual(json.loads(download.call_args.args[1])["verificações"],json.loads(caso)["verificações"])

    def test_borda(self):
        app=AppTest.from_file(str(APP),default_timeout=25).run()
        next(s for s in app.selectbox if s.label=="Lado esquerdo").select("Borda livre").run()
        self.assertFalse(app.exception)
        self.assertFalse(any("Verificar a armadura de costura" in w.label for w in app.checkbox))
        self.assertTrue(any("114 mm" in msg.value for msg in app.info))

    def test_legado_e_dados_invalidos(self):
        c=referencia()
        d={"versão":"0.1.0","viga":"B1","perfil":"W 460 × 52,0","pino":"CISER • linha 177 / SD",
           "deck":"Metform • MF 75","entrada_mm_MPa_kNm_kN":asdict(c),"seções_críticas":[[2000,130]],
           "Ma_Rd_FLA_kNm":100,"momentos_ELS_kNm":[40,50,60]}
        app=AppTest.from_file(str(APP),default_timeout=25).run()
        app.file_uploader[0].upload("antigo.json",json.dumps(d).encode(),"application/json").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.warning)
        self.assertFalse(app.metric)
        next(v for v in app.number_input if v.label.startswith("Largura livre da nervura na meia altura")).set_value(137.).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,"607,7 kN·m")
        for invalido in [b"{}",b"[]",b'{"formato":"lro.viga-mista/1","formulario":{"t":NaN}}']:
            with self.assertRaises(ValueError):
                ler_caso(invalido)

    def test_documentos_com_figuras_e_resultado(self):
        c=replace(referencia(),msd=900)
        r=verifica(c)
        figs=secao(c),longitudinal(c,r)
        self.assertNotEqual(figs[0],secao(replace(c,paralelo=True)))
        meta={"viga":"V teste","perfil":"W 460","deck":"MF 75","pino":"Ø19"}
        for detalhada in (True,False):
            blocos=conteudo(c,r,r["checks"],meta,["Conferir execução."],figs,detalhada)
            b=pdf(blocos)
            self.assertTrue(b.startswith(b"%PDF-"))
            doc=Document(BytesIO(word(blocos)))
            self.assertEqual(len(doc.inline_shapes),2 if detalhada else 1)
            self.assertIn("REPROVADO nas verificações executadas",[p.text for p in doc.paragraphs])
            self.assertTrue(any("Reprovado"==cell.text for t in doc.tables for row in t.rows for cell in row.cells))
