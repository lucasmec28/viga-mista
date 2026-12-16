"""Rascunho da verificação de flecha do perfil durante a concretagem."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ELS = "Verificar flecha durante"
OBRA = "Conferir esforços da fase"
FLECHA = "Flecha relativa na concretagem"
LIMITE = "Limite de flecha na concretagem"


class FlechaObra(TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60)
        self.inicial = self.editar()
        self.editar((ELS, True))
        self.editar((FLECHA, 4.25), (LIMITE, 20.))

    def campo(self, prefixo):
        itens = [w for w in self.app if getattr(w, "label", "").startswith(prefixo)]
        self.assertEqual(len(itens), 1, prefixo)
        return itens[0]

    def editar(self, *pares):
        for campo, valor in pares:
            self.campo(campo).set_value(valor)
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))

    def test_restaura_numeros_sem_aceite(self):
        self.editar(("Modelo/revisão e combinação", "Modelo 04"))
        self.campo("Confirmar valor informado").click()
        self.assertIn("obra", self.editar()["confirmacoes_els"])
        oculto = self.editar((ELS, False))
        self.assertTrue({"obra/flecha", "obra/limite_flecha"}.isdisjoint(oculto["formulario"]))
        self.assertNotIn("obra", oculto["confirmacoes_els"])
        self.editar()
        volta = self.editar((ELS, True))
        self.assertEqual((self.campo(FLECHA).value, self.campo(LIMITE).value), (4.25, 20.))
        self.assertNotIn("obra", volta["confirmacoes_els"])
        self.assertIn("Concretagem • confirme a origem da flecha para os dados atuais.",
                      volta["verificacoes_externas_pendentes"])
        self.editar((FLECHA, 0.), (LIMITE, 15.), (ELS, False))
        self.editar((ELS, True))
        self.assertEqual((self.campo(FLECHA).value, self.campo(LIMITE).value), (0., 15.))

    def test_desativar_obra_descarta_rascunho_oculto(self):
        self.editar((ELS, False))
        self.editar((OBRA, False))
        self.editar((OBRA, True))
        self.assertFalse(self.campo(ELS).value)
        self.editar((ELS, True))
        self.assertIsNone(self.campo(FLECHA).value)
        self.assertIsNone(self.campo(LIMITE).value)

    def test_importacao_descarta_rascunho_anterior(self):
        self.editar((ELS, False))
        self.app.file_uploader[0].upload("outro.json", json.dumps(self.inicial).encode(), "application/json")
        self.editar()
        self.campo("Importar caso").click()
        self.editar()
        self.assertNotIn("entradas/0", self.app.session_state)
        self.editar((ELS, True))
        self.assertIsNone(self.campo(FLECHA).value)
        self.assertIsNone(self.campo(LIMITE).value)
