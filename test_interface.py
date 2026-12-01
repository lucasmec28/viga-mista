import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1]/"app.py"


class Interface(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP),default_timeout=20).run()
        self.assertFalse(self.app.exception)

    def campo(self, tipo, rotulo):
        return next(w for w in getattr(self.app,tipo) if w.label.startswith(rotulo))

    def test_exemplo_e_troca_de_deck(self):
        self.assertEqual(len(self.app.metric),3)
        self.campo("selectbox","Steel deck").select("MBP • SD-75/795").run()
        self.assertFalse(self.app.exception)
        self.assertTrue(self.app.error)

    def test_fu_de_catalogo_indisponivel(self):
        self.campo("selectbox","Fornecedor").select("CISER • linha 177 / SD").run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.metric)
        self.campo("number_input","fu do pino").set_value(450.0).run()
        self.assertEqual(len(self.app.metric),3)

    def test_ponto_costura_els_e_construcao(self):
        for tag in ["Conferir esforços","Verificar a armadura","Inserir momentos","Conferir flecha","Há cargas concentradas"]:
            self.campo("checkbox",tag).check().run()
        self.assertFalse(self.app.exception)
        self.assertIn("Costura mínima em cada plano d-d",self.app.dataframe[0].value["Verificação"].values)
        self.assertIn("Construção • cortante do aço",self.app.dataframe[0].value["Verificação"].values)
