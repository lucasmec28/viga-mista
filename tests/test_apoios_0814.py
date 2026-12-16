"""Conciliação dos incrementos de flecha após mudança de vínculos."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from diagramas import MODELO, integrar_diagramas, ler_diagramas
from servico import conferir_apoios_csv


OBRA = (MODELO + "aco;5000;10000;150;-150;23929.6128\n"
                "aco;0;5000;-150;150;23929.6128\n")
LIBERACAO = "curta;0;10000;150;150;51007.30407516778\n"


class ApoiosDaFlecha(TestCase):
    def test_liberacao_apos_a_cura(self):
        # Carga de 120 kN no centro. O incremento uniforme de 150 kN·m
        # descarrega os engastes e atua na seção composta.
        antes = ler_diagramas(OBRA, 10000)
        depois = ler_diagramas(OBRA + LIBERACAO, 10000)
        self.assertEqual(conferir_apoios_csv(antes, "Total", True), {"esquerdo": -150., "direito": -150.})
        self.assertFalse(conferir_apoios_csv(antes, "Total", False))
        self.assertFalse(conferir_apoios_csv(antes, "Incremental", True))
        self.assertFalse(conferir_apoios_csv(depois, "Total", True))
        inicial = integrar_diagramas(antes, 10000)["flecha_mm"]
        final = integrar_diagramas(depois, 10000)["flecha_mm"]
        self.assertAlmostEqual(inicial, 13.059133159)
        self.assertAlmostEqual(final, 31.438853809)
        self.assertLess(inicial, 10000/350)
        self.assertGreater(final, 10000/350)

    def test_soma_por_extremidade_e_cancelamento(self):
        fases = ler_diagramas(MODELO + "aco;0;10000;-0.3;-20;20000\n"
                             "curta;0;10000;0.1;30;40000\n"
                             "longa;0;10000;0.2;-5;31000\n", 10000)
        self.assertEqual(conferir_apoios_csv(fases, "Total", True), {"direito": 5.})
        fases = ler_diagramas(MODELO + "curta;0;10000;8;-8;40000\n", 10000)
        self.assertEqual(conferir_apoios_csv(fases, "Total", True), {"esquerdo": 8., "direito": -8.})

    def test_confirmacao_e_documento_vinculados_ao_csv(self):
        baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=60)

        def rodar():
            baixar.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            return json.loads(next(x.args[1] for x in baixar.call_args_list if x.args[0] == "Exportar caso em JSON"))

        def campo(tipo, nome):
            return next(w for w in app.get(tipo) if w.label.startswith(nome))

        rodar()
        campo("number_input", "Vão da viga").set_value(10000.)
        campo("checkbox", "Conferir flecha (ELS)").check()
        rodar()
        campo("radio", "Como verificar a flecha").set_value("Calcular com diagramas por fase (CSV)")
        rodar()
        campo("file_uploader", "Diagramas de serviço").upload("obra.csv", OBRA.encode(), "text/csv")
        rodar()
        self.assertTrue(any("apoio direito = -150,00" in w.value for w in app.warning))
        campo("text_input", "Origem dos diagramas").set_value("Modelo ELS R1")
        rodar()
        campo("button", "Confirmar diagramas").click()
        d = rodar()
        self.assertTrue(any("momento acumulado no CSV" in p for p in d["pendente"]))
        self.assertNotEqual(d["situacao"], "ATENDE")
        self.assertTrue(any("conciliação dos binários" in p for p in d["verificacoes_externas_pendentes"]))
        campo("checkbox", "Conferi os binários aplicados nas extremidades").check()
        d = rodar()
        self.assertIn("binario_csv", d["excecoes_conferidas"])
        self.assertFalse(any("momento acumulado no CSV" in p for p in d["pendente"]))
        campo("text_input", "Conciliação dos binários").set_value("Modelo ELS R1, item 3")
        d = rodar()
        self.assertIn("binario_csv", d["referencias_fechamento"]["referencias"])
        campo("file_uploader", "Diagramas de serviço").upload("final.csv", (OBRA+LIBERACAO).encode(), "text/csv")
        d = rodar()
        self.assertNotIn("binario_csv", d["excecoes_conferidas"])
        self.assertFalse(any("momento acumulado no CSV" in w.value for w in app.warning))
        campo("text_input", "Origem dos diagramas").set_value("Modelo ELS R2")
        rodar()
        campo("button", "Confirmar diagramas").click()
        d = rodar()
        self.assertNotIn("momentos_residuais_apoios_kNm", d["resultado_diagramas_els"])
        self.assertAlmostEqual(d["resultado_diagramas_els"]["flecha_mm"], 31.438853809)
        self.assertEqual(d["situacao"], "REPROVADO")
