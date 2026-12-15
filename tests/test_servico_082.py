"""Regressões A04 e A05, incluindo o JSON que o usuário efetivamente baixa."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import E
from diagramas import MODELO, ler_diagramas
from servico import FIXO, LIMITE_MM, PROPORCIONAL

APP = Path(__file__).resolve().parents[1] / "app.py"


def csv(m):
    return MODELO + f"aco;0;3250;0;{m};8581\naco;3250;6500;{m};0;8581\n"


def campo(app, inicio, tipo="number_input"):
    return next(w for w in getattr(app, tipo) if w.label.startswith(inicio))


class Servico(unittest.TestCase):
    def setUp(self):
        captura = patch("streamlit.download_button", return_value=False)
        self.baixar = captura.start()
        self.addCleanup(captura.stop)

    def exportar(self, app):
        self.assertFalse(app.exception)
        return json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))

    def abrir(self, dados=None):
        app = AppTest.from_file(str(APP), default_timeout=40).run()
        if dados is None:
            campo(app, "Nervuras em relação", "radio").set_value("Paralelas")
            campo(app, "Conferir flecha (ELS)", "checkbox").check().run()
            campo(app, "Espaçamento longitudinal").set_value(100.).run()
        else:
            campo(app, "Arquivo do Viga Mista", "file_uploader").upload(
                "caso.json", json.dumps(dados).encode(), "application/json").run()
            campo(app, "Importar caso", "button").click().run()
        self.assertFalse(app.exception)
        return app

    def test_limite_acompanha_vao_e_divisor(self):
        app = self.abrir()
        campo(app, "M de carga uniforme em todo o vão · Pré-cura").set_value(100.)
        campo(app, "Vão da viga").set_value(5000.).run()
        self.assertTrue(campo(app, LIMITE_MM).disabled)
        self.assertAlmostEqual(campo(app, LIMITE_MM).value, 5000 / 350)
        self.assertTrue(any("Flecha calculada" in w.value and "NÃO ATENDE" in w.value
                            for w in app.markdown))
        campo(app, "Divisor do vão").set_value(500.).run()
        dados = self.exportar(app)
        self.assertNotIn(LIMITE_MM, dados["formulario"])
        self.assertEqual(dados["criterio_flecha"], {"tipo": PROPORCIONAL, "divisor": 500., "limite_mm": 10.})
        # O resultado derivado nunca se sobrepõe aos dados de entrada.
        dados["criterio_flecha"]["limite_mm"] = 999.
        app = self.abrir(dados)
        self.assertEqual(campo(app, LIMITE_MM).value, 10.)

    def test_limite_fixo_082_e_legado(self):
        app = self.abrir()
        campo(app, "M de carga uniforme em todo o vão · Pré-cura").set_value(10.)
        campo(app, "Critério do limite", "radio").set_value(FIXO).run()
        campo(app, LIMITE_MM).set_value(12.5).run()
        dados = self.exportar(app)
        self.assertNotIn("flecha/divisor", dados["formulario"])
        self.assertEqual(campo(self.abrir(dados), LIMITE_MM).value, 12.5)
        dados["versão"] = "0.8.1"
        del dados["formulario"]["flecha/criterio"], dados["criterio_flecha"]
        app = self.abrir(dados)
        self.assertTrue(self.exportar(app)["criterio_flecha"]["pendente"])
        self.assertFalse(any("Flecha calculada" in w.value for w in app.markdown))
        campo(app, "Confirmar limite fixo", "button").click().run()
        campo(app, "Vão da viga").set_value(5000.).run()
        self.assertEqual(campo(app, "Critério do limite", "radio").value, FIXO)
        self.assertEqual(campo(app, LIMITE_MM).value, 12.5)
        self.assertTrue(any("Limite anterior" in w.value for w in app.warning))
        pendente = self.exportar(app)
        self.assertTrue(pendente["criterio_flecha"]["pendente"])
        app = self.abrir(pendente)
        campo(app, "Critério do limite", "radio").set_value(PROPORCIONAL).run()
        campo(app, "Critério do limite", "radio").set_value(FIXO).run()
        self.assertTrue(self.exportar(app)["criterio_flecha"]["pendente"])
        self.assertFalse(any("Flecha calculada" in w.value for w in app.markdown))
        campo(app, "Confirmar limite fixo", "button").click().run()
        confirmado = self.exportar(app)["criterio_flecha"]
        self.assertFalse(confirmado.get("pendente"))
        self.assertEqual(confirmado["vao_confirmado_mm"], 5000.)
        self.assertTrue(any("Flecha calculada" in w.value for w in app.markdown))

    def test_gradiente_infinito_nao_vira_flecha_nula(self):
        t = MODELO + "aco;0;1e-307;0;100;8581\naco;1e-307;6500;100;0;8581\n"
        with self.assertRaisesRegex(ValueError, "comprimento do trecho"):
            ler_diagramas(t, 6500.)

    def confirmar(self, app, origem):
        campo(app, "Origem dos diagramas", "text_input").set_value(origem).run()
        campo(app, "Confirmar diagramas", "button").click().run()
        self.assertFalse(app.exception)

    def caso_confirmado(self):
        app = self.abrir()
        campo(app, "Como verificar a flecha", "radio").set_value("Calcular com diagramas por fase (CSV)").run()
        campo(app, "Diagramas de serviço", "file_uploader").upload("a.csv", csv(80).encode(), "text/csv").run()
        self.confirmar(app, "Modelo A")
        return self.exportar(app)

    def test_csv_pendente_substitui_anterior_antes_de_confirmar(self):
        a = self.caso_confirmado()
        self.assertAlmostEqual(a["resultado_diagramas_els"]["flecha_mm"], 80e6 * 6500**2 / (12 * E * 8581e4))
        app = self.abrir(a)
        campo(app, "Diagramas de serviço", "file_uploader").upload("a.csv", csv(100).encode(), "text/csv").run()
        pendente = self.exportar(app)
        app = self.abrir(pendente)
        for caso in [pendente, self.exportar(app)]:
            self.assertIsNone(caso.get("resultado_diagramas_els"))
            registro = caso["diagramas_ativos_els"]
            self.assertEqual(registro["csv"], csv(100))
            self.assertEqual(registro["estado"], "pendente")
            self.assertNotIn("assinatura", registro)
        self.confirmar(app, "Modelo B")
        campo(app, "Divisor do vão").set_value(500.).run()
        b = self.exportar(app)
        self.assertAlmostEqual(b["resultado_diagramas_els"]["flecha_mm"], 100e6 * 6500**2 / (12 * E * 8581e4))
        b["diagramas_ativos_els"]["csv"] = csv(80)
        self.assertIsNone(self.exportar(self.abrir(b)).get("resultado_diagramas_els"))

    def test_remover_csv_importado_ou_substituto_nao_reativa_anterior(self):
        a = self.caso_confirmado()
        app = self.abrir(a)
        campo(app, "Remover diagramas de serviço", "button").click().run()
        self.assertIsNone(self.exportar(app)["diagramas_ativos_els"])
        # A restauração de uma sessão após JSON incompatível também preserva a remoção.
        invalido = dict(a, formulario={**a["formulario"], "campo inesperado": 2})
        campo(app, "Arquivo do Viga Mista", "file_uploader").clear().run()
        campo(app, "Arquivo do Viga Mista", "file_uploader").upload(
            "invalido.json", json.dumps(invalido).encode(), "application/json").run()
        campo(app, "Importar caso", "button").click().run()
        self.assertTrue(any("caso anterior" in w.value for w in app.error))
        self.assertIsNone(self.exportar(app)["diagramas_ativos_els"])
        app = self.abrir(a)
        campo(app, "Diagramas de serviço", "file_uploader").upload("b.csv", b"erro", "text/csv").run()
        self.assertTrue(any("cabeçalho" in w.value for w in app.error))
        self.assertIsNone(self.exportar(app).get("resultado_diagramas_els"))
        campo(app, "Diagramas de serviço", "file_uploader").clear().run()
        self.assertIsNone(self.exportar(app)["diagramas_ativos_els"])
        app.run()
        self.assertIsNone(self.exportar(app).get("resultado_diagramas_els"))


if __name__ == "__main__":
    unittest.main()
