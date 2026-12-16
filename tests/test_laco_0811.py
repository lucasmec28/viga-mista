"""Geometria do laço de borda nos limites da mesa e da capa."""
import json
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import verifica
from fechamento import calcular_laco, situacao
from test_memorias_082 import blocos, caso, equacoes


class LimitesLaco(TestCase):
    def test_faces_da_barra_e_exigencia_de_encaixe(self):
        for altura, abaixo, diametro, z, exige in (
            (90, 83.71, 6.3, -0.01, False),
            (90, 83.70, 6.3, 0, True),
            (90, 83.69, 6.3, 0.01, True),
            (90.07, 30.08, 10, 49.99, True),
            (90.07, 30.07, 10, 50, False),
            (90.07, 30.06, 10, 50.01, False),
        ):
            with self.subTest(altura=altura, abaixo=abaixo, diametro=diametro):
                c = replace(caso(), altura_pino=altura)
                r = verifica(c)
                dados, checks = calcular_laco(r["q_max"], 1, 125, 500, abaixo, altura, diametro, 50)
                self.assertEqual(dados["entra_na_nervura"], exige)
                self.assertEqual(situacao(checks, [], []), "REPROVADO" if z < 0 else "ATENDE")
                exportado = json.loads(json.dumps(dados))
                self.assertEqual(exportado["face_inferior_acima_mesa_mm"], z)
                meta = {"borda": {"laco": dados}}
                memoria = equacoes(blocos(c, r, r["checks"] + checks, meta))
                self.assertEqual(memoria["z_inf_U"], z)

    def test_exigencia_na_tela_acompanha_a_cota_exata(self):
        with patch("streamlit.download_button", return_value=False):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                    default_timeout=45).run()

            def campo(rotulo, tipo="number_input"):
                return next(w for w in getattr(app, tipo) if w.label.startswith(rotulo))

            campo("Lado esquerdo", "selectbox").select("Borda livre")
            campo("Pino alinhado", "checkbox").check()
            app.run()
            self.assertFalse(app.exception)
            for hs, aba, diam, exige in ((90., 83.7, 6.3, True), (90.07, 30.07, 10., False)):
                campo("Altura do pino após").set_value(hs)
                campo("Topo do stud até").set_value(aba)
                campo("Diâmetro da barra do laço").set_value(diam)
                campo("Área resistente efetiva").set_value(125.)
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(any(w.label.startswith("Encaixe do laço") for w in app.text_input), exige)
