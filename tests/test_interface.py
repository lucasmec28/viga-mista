import unittest
import json
from pathlib import Path
from streamlit.testing.v1 import AppTest
from arquivos import FORMATO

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

    def test_larguras_automaticas_e_trapezio(self):
        for deck, bf in [("MBP • SD-50/915","134,0"),("MBP • SD-75/795","118,0"),
                         ("Metform • MF 50","152,5"),("Metform • MF 75","137,0"),
                         ("ArcelorMittal Perfilor • Polydeck 59S","92,0")]:
            self.campo("selectbox","Steel deck").select(deck).run()
            self.assertIn(f"**bF adotada = {bf} mm**",[item.value for item in self.app.markdown])
        self.assertTrue(any("eₘₕ adotado = 19,5 mm" in item.value for item in self.app.markdown))
        self.campo("selectbox","Largura da nervura").select("Calcular pelas cotas do trapézio").run()
        self.assertFalse(self.app.metric)
        self.campo("number_input","Largura livre no fundo").set_value(160.0).run()
        self.campo("number_input","Largura livre no topo").set_value(100.0).run()
        self.assertIn("**bF adotada = 100,0 mm**",[item.value for item in self.app.markdown])
        self.assertTrue(any("eₘₕ adotado = 55,5 mm" in item.value for item in self.app.markdown))
        self.assertFalse(self.app.exception)

    def test_importa_largura_040_sem_perder_a_medida(self):
        form = self.app.session_state["ultimo_formulario"].copy()
        deck = form["Steel deck"]
        del form[f"origem_bF/{deck}"]
        form["Largura média útil da nervura bF (mm) • conferir no corte"] = 126.0
        antigo = json.dumps({"formato":FORMATO,"versão":"0.4.0","formulario":form}).encode()
        self.app.file_uploader[0].upload("anterior.json",antigo,"application/json").run()
        self.app.button[0].click().run()
        self.assertEqual(self.campo("number_input","Largura bF adotada no projeto").value,126.0)
        self.campo("selectbox","Largura da nervura").select("Automático pelo modelo").run()
        self.assertIn("**bF adotada = 134,0 mm**",[item.value for item in self.app.markdown])
        self.assertFalse(self.app.exception)

    def test_ponto_costura_els_e_construcao(self):
        for tag in ["Conferir esforços","Verificar a armadura","Inserir momentos","Conferir flecha","Há cargas concentradas"]:
            self.campo("checkbox",tag).check().run()
        self.assertFalse(self.app.exception)
        self.campo("number_input","Construção • máximo |VSd|").set_value(15.).run()
        self.assertIn("Costura mínima em cada plano d-d",self.app.dataframe[0].value["Verificação"].values)
        self.assertIn("Construção • cortante do aço",self.app.dataframe[0].value["Verificação"].values)
