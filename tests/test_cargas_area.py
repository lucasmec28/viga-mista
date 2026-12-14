import json
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, VERSAO
from cargas_area import faixa_mm, preparar_cargas


class CargasArea(unittest.TestCase):
    def test_faixas_e_fases(self):
        faixas = (faixa_mm(2400, 800), faixa_mm(3600))
        d = preparar_cargas({"obra_sc": 1, "oper_sc": 3, "oper_cp": -0.3}, faixas)
        self.assertAlmostEqual(d["largura_m"], 2.6)
        self.assertAlmostEqual(d["linhas"][0]["linear_kNm"], 2.6)
        self.assertAlmostEqual(d["linhas"][1]["linear_kNm"], -.78)
        self.assertAlmostEqual(d["linhas"][2]["linear_kNm"], 7.8)
        self.assertEqual(faixa_mm(borda_mm=420), 420)
        self.assertEqual(faixa_mm(2000, sem_laje=True), 0)
        self.assertEqual(preparar_cargas({"obra_cp": 0},(0,0))["linhas"][0]["linear_kNm"],0)

    def test_dados_invalidos(self):
        for valor in (float("nan"), True, "2", float("inf")):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                preparar_cargas({"oper_cp": valor}, (500,500))

    def test_interface_e_json(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
        self.assertFalse(app.exception)
        valores = app.session_state["ultimo_formulario"].copy()
        resultados = {m.label:m.value for m in app.metric}
        arquivo = dict(formato=FORMATO, versão="0.8.0", formulario=valores)
        def abrir(arquivo):
            app.file_uploader[0].upload("caso.json",json.dumps(arquivo).encode(),"application/json").run()
            next(w for w in app.button if w.label=="Importar caso").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["ultimo_formulario"],valores)
        abrir(arquivo)
        arquivo.update(versão=VERSAO,cargas_area_entradas={"oper_sc":3.0},
                       conversao_cargas_area={"largura_m":999})
        abrir(arquivo)
        self.assertEqual({m.label:m.value for m in app.metric},resultados)
        achado = next(df.value for df in app.dataframe if "Carga linear (kN/m)" in df.value.columns)
        self.assertEqual(achado.iloc[0]["Carga linear (kN/m)"],"4,8750")
        next(w for w in app.selectbox if w.label=="Lado esquerdo").select("Sem laje").run()
        self.assertFalse(app.exception)
        achado = next(df.value for df in app.dataframe if "Carga linear (kN/m)" in df.value.columns)
        self.assertEqual(achado.iloc[0]["Carga linear (kN/m)"],"2,4375")

    def test_memoria_com_cargas(self):
        from io import BytesIO
        from unittest.mock import patch
        from docx import Document
        from memoria import conteudo, pdf, word
        with patch("memoria.conteudo", wraps=conteudo) as exportacao:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
            next(w for w in app.checkbox if w.label.startswith("Inserir cargas por área")).check().run()
            next(w for w in app.number_input if w.label.startswith("Operação • Sobrecarga (kN/m²)")).set_value(3.).run()
            self.assertFalse(app.exception)
            blocos = conteudo(*exportacao.call_args.args)
            doc = Document(BytesIO(word(blocos)))
            self.assertIn("4,8750",[c.text for t in doc.tables for row in t.rows for c in row.cells])
            self.assertTrue(pdf(blocos).startswith(b"%PDF"))
