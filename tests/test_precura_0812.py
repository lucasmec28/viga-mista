"""Conciliação da fase de aço por seção, incluindo o caso da auditoria 0.8.11."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import FASES_ELS, VINCULO
from diagramas import MODELO
from interface_fases import FIXA, conferir_pre_cura


class PreCuraPorSecao(unittest.TestCase):
    def conferir(self, vao=0, apoios=None, positivo=220, negativo=60, csv=None, parcela="Total"):
        campos = {"obra/positivo/msd/kN·m": positivo, "obra/negativo/msd/kN·m": negativo,
                  "obra/vsd": 200, "flecha/parcela": parcela}
        return conferir_pre_cura(False, campos, [vao, 120, 150], [], apoios or {}, csv)

    def test_apoio_nao_supre_a_pre_cura_do_vao(self):
        for csv in (None, {"extremos_pre_cura_kNm": [-40, 160]}):
            sem = self.conferir(csv=csv)
            self.assertEqual(len(sem), 1)
            self.assertIn("vão", sem[0])
            for lado in ("esquerdo", "direito"):
                apoio = {lado: (-40, -65)}
                self.assertEqual(self.conferir(apoios=apoio, csv=csv), sem)
                self.assertFalse(self.conferir(160, apoio, csv=csv))
                self.assertFalse(self.conferir(None, apoio, csv=csv))

    def test_apoios_independentes_e_zero_explicito(self):
        apoios = {"esquerdo": (-40, -65), "direito": (0, -20)}
        aviso, = self.conferir(160, apoios)
        self.assertIn("apoio direito", aviso)
        self.assertNotIn("esquerdo", aviso)
        self.assertEqual(len(self.conferir(0, apoios)), 2)
        self.assertFalse(self.conferir(160, {"direito": (0, -20)}, negativo=0))
        self.assertFalse(self.conferir(160, {}))

    def test_momento_negativo_isolado_nao_exige_positivo(self):
        apoio = {"esquerdo": (-40, -65)}
        self.assertFalse(self.conferir(0, apoio, positivo=0, csv={"extremos_pre_cura_kNm": [-40, 0]}))
        self.assertFalse(self.conferir(0, apoio, positivo=0))
        self.assertFalse(self.conferir(0, apoio, positivo=0, parcela="Incremental",
                                        csv={"extremos_pre_cura_kNm": [-40, 0]}))

    def test_csv_confirmado_localiza_o_apoio_e_exige_justificativa(self):
        baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=60)

        def editar(*pares):
            for prefixo, valor in pares:
                next(w for t in ("number_input", "text_input", "selectbox", "checkbox", "radio")
                     for w in tela.get(t) if w.label.startswith(prefixo)).set_value(valor)
            baixar.reset_mock()
            tela.run()
            self.assertFalse(tela.exception)
            return json.loads(next(c.args[1] for c in baixar.call_args_list if c.args[0]=="Exportar caso em JSON"))

        editar()
        editar((VINCULO, FIXA), ("Vão da viga", 8000.), ("Construção • momento positivo", 220.),
               ("Construção • momento negativo", 60.), ("Construção • máximo", 200.))
        editar(("Momento negativo • apoio esquerdo", 80.), ("Momento negativo • apoio direito", 60.),
               ("Momento positivo máximo", 140.), ("Cortante máximo", 130.),
               ("Primeiro ponto de momento", 1000.), ("Segundo ponto de momento", 7000.),
               ("Posição do máximo positivo", 4000.), ("Inserir momentos de serviço", True),
               ("Conferir flecha (ELS)", True))
        editar(*zip(FASES_ELS, (0., 120., 150.)), ("ELS pré-cura no apoio esquerdo", -40.),
               ("ELS pós-cura no apoio esquerdo", -65.), ("ELS pré-cura no apoio direito", 0.),
               ("ELS pós-cura no apoio direito", -25.),
               ("Como verificar a flecha", "Calcular com diagramas por fase (CSV)"))
        csv = MODELO+"aco;4000;8000;160;0;8581\naco;0;4000;-40;160;8581\n"
        next(w for w in tela.file_uploader if w.label=="Diagramas de serviço").upload("d.csv", csv.encode(), "text/csv")
        editar()
        editar(("Origem dos diagramas", "Ensaio R1"))
        next(w for w in tela.button if w.label.startswith("Confirmar diagramas")).click()
        d = editar()
        self.assertEqual(d["resultado_diagramas_els"]["apoios_pre_cura_kNm"], {"esquerdo": -40., "direito": 0.})
        aviso, = d["alertas_pre_cura"]
        self.assertIn("vão", aviso)
        self.assertTrue(any(p.startswith("Pré-cura") for p in d["pendente"]))
        self.assertTrue(any(w.label.startswith("Conciliação da pré-cura") for w in tela.text_input))
        aceito = editar(("Conferi no modelo por que a parcela", True))
        self.assertIn("pre_cura", aceito["excecoes_conferidas"])
        self.assertNotIn("pre_cura", editar(("ELS pré-cura no apoio esquerdo", -39.))["excecoes_conferidas"])
