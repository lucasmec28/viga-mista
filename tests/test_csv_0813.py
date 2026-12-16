"""A seção reprovada do lote volta somente no projeto, vínculo e lote de origem."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import VINCULO
from interacao import MODELO_CORTE, MODELO_CRITICAS
from interface_fases import BIAP, FIXA

LOTE = MODELO_CORTE + "L4;0;3250;6500;310;235"
SECOES = MODELO_CRITICAS + "L4;3250;1500;300"
CARGAS = "Há cargas concentradas"
REGIOES = "Regiões positivas ELU"
CSV = "Seções críticas do lote"
DADO = "secoes_criticas_lote_csv"


class Csv0813(TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=60)
        self.editar()
        self.editar(("Nervuras em relação", "Paralelas"))
        self.vazio = self.editar(("Espaçamento longitudinal", 120.), (CARGAS, True), (REGIOES, LOTE))
        self.antes = self.editar((CSV, SECOES))
        self.conferir(self.antes)

    def editar(self, *pares):
        for nome, valor in pares:
            next(w for tipo in ("selectbox", "radio", "number_input", "checkbox", "text_area")
                 for w in self.app.get(tipo) if w.label.startswith(nome)).set_value(valor)
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))

    def abrir(self, dados):
        self.app.file_uploader[0].clear().upload("teste.json", json.dumps(dados).encode(), "application/json")
        self.editar()
        next(b for b in self.app.button if b.label == "Importar caso").click()
        return self.editar()

    def conferir(self, d):
        self.assertEqual(d["situacao"], "REPROVADO")
        self.assertEqual(d[DADO], SECOES)
        self.assertTrue(any("REPROVADO" in e.value and "L4" in e.value for e in self.app.error))
        self.assertEqual([(s["combinacao"], s["secao_mm"], s["requeridos"], s["disponiveis"])
                          for s in d["secoes_criticas_lote"]], [("L4", 1500., 25, 12)])

    def test_cargas_e_recolagem(self):
        for campo, vazio, valor in ((CARGAS, False, True), (REGIOES, "", " \n" + LOTE + "\n")):
            oculto = self.editar((campo, vazio))
            self.assertFalse(oculto[DADO])
            self.assertFalse(oculto["secoes_criticas_lote"])
            self.assertTrue(any("CSV de seções" in x.value for x in self.app.warning))
            self.editar()
            d = self.editar((campo, valor))
            self.conferir(d)
            self.assertTrue(any("CSV de seções" in x.value for x in self.app.info))
            self.assertEqual(d, self.antes)
            self.assertEqual(self.editar(), d)

    def test_lote_vinculo_e_ultima_edicao(self):
        self.conferir(self.editar((REGIOES, LOTE.replace("310;", "311;"))))
        self.conferir(self.editar((REGIOES, LOTE)))
        outro = LOTE.replace("L4;", "L5;")
        texto = SECOES.replace("1500;", "1450;")
        self.assertFalse(self.editar((CSV, texto), (REGIOES, outro))[DADO])
        self.editar((CSV, SECOES.replace("L4;", "L5;")))
        self.assertEqual(self.editar((REGIOES, LOTE))[DADO], texto)
        self.editar((VINCULO, FIXA))
        self.assertFalse(self.editar((CARGAS, True), (REGIOES, LOTE))[DADO])
        self.assertEqual(self.editar((VINCULO, BIAP))[DADO], texto)
        self.assertEqual(self.editar((REGIOES, outro))[DADO], SECOES.replace("L4;", "L5;"))

    def test_importacao_exclusao_e_isolamento(self):
        self.conferir(self.abrir(self.antes))
        self.editar((CARGAS, False))
        self.conferir(self.editar((CARGAS, True)))
        self.editar((CSV, ""), (CARGAS, False))
        self.assertFalse(self.editar((CARGAS, True))[DADO])
        self.editar((CSV, SECOES))
        oculto = self.editar((CARGAS, False))
        self.assertEqual(self.abrir(dict(oculto, secoes_criticas_lote_csv=SECOES)), oculto)
        self.assertTrue(any("CSV de seções exige" in e.value for e in self.app.error))
        invalido = dict(self.antes, formulario={**self.antes["formulario"], "extra": True})
        self.assertEqual(self.abrir(invalido), oculto)
        self.conferir(self.editar((CARGAS, True)))
        self.editar((CARGAS, False))
        self.assertEqual(self.abrir(self.vazio), self.vazio)
        self.editar((CARGAS, False))
        self.assertFalse(self.editar((CARGAS, True))[DADO])

    def test_colagem_conjunta_substitui_os_dois_campos(self):
        outro = LOTE.replace("L4;", "L9;")
        itens = SECOES.replace("L4;", "L9;")
        self.assertEqual(self.editar((REGIOES, outro), (CSV, itens))[DADO], itens)
        self.assertEqual(self.editar((REGIOES, LOTE))[DADO], SECOES)
        self.assertEqual(self.editar((REGIOES, outro))[DADO], itens)
