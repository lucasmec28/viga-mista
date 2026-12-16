"""B04 e B05. Lotes ELU e costura no fluxo de fechamento e reabertura."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from interacao import MODELO_CORTE, MODELO_CRITICAS


APP = Path(__file__).resolve().parents[1] / "app.py"
LOTE = MODELO_CORTE + "C1;0;4250;8500;"
SECOES = MODELO_CRITICAS + "C1;4250;2125;20"


class Interface086(unittest.TestCase):
    def setUp(self):
        self.download = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(APP), default_timeout=40)
        self.editar()
        self.editar(
            ("Vão da viga", 8500.), ("Perfil de aço", "W 200 × 15,0"),
            ("Especificação do aço do perfil", "ASTM A572 Gr 50 - sintético"),
            ("Momento positivo máximo", 50.), ("Cortante máximo", 30.),
            ("A envoltória tem momento negativo", "Não"),
            ("Condição construtiva", "Escorada conforme L.1.1.2 g"),
            ("Confirmei que não há seções", True), ("Pino alinhado diretamente", True),
            ("Construção • momento positivo", 0.), ("Construção • momento negativo", 0.),
            ("Construção • máximo |VSd|", 0.), ("Inserir momentos de serviço", True),
            ("Conferir flecha (ELS)", True),
        )
        self.editar(("Pós-cura de curta", 25.),
                    ("M de carga uniforme em todo o vão · Pós-cura de curta", 25.))

    def campo(self, prefixo):
        tipos = ("number_input", "selectbox", "text_input", "text_area", "radio", "checkbox", "button")
        campos = [w for tipo in tipos for w in self.app.get(tipo) if w.label.startswith(prefixo)]
        self.assertEqual(len(campos), 1, prefixo)
        return campos[0]

    def editar(self, *pares):
        for nome, valor in pares:
            self.campo(nome).set_value(valor)
        self.download.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        bruto = next(c.args[1] for c in self.download.call_args_list if c.args[0] == "Exportar caso em JSON")
        self.exportado = bruto.encode("utf-8")
        return json.loads(bruto)

    def reabrir(self):
        self.app.file_uploader[0].set_value(("sintetico.json", self.exportado, "application/json"))
        # O mesmo JSON deve substituir uma edição posterior, não apenas manter a tela.
        anterior = self.campo("Identificação da viga").value
        self.editar(("Identificação da viga", "Rascunho posterior à exportação"))
        self.campo("Importar caso").click()
        novo = self.editar()
        self.assertEqual(self.campo("Identificação da viga").value, anterior)
        return novo

    def fechar(self):
        """Tenta todas as confirmações disponíveis, inclusive quando o CSV é inválido."""
        for w in self.app.checkbox:
            if w.key.startswith(("cobertura_elu/", "cobertura_locais/")) and not w.disabled:
                w.set_value(True)
        for w in self.app.text_input:
            if w.key.startswith("fechamento/"):
                w.set_value("Referência sintética " + w.key.split("/")[-1])
        dados = self.editar()
        for w in self.app.checkbox:
            if w.key.startswith("fechamento/confirmado/") and not w.disabled:
                w.set_value(True)
                dados = self.editar()
                break
        return dados

    def test_b04_regioes_com_prefixo_calculadas_antes_e_depois_do_json(self):
        for prefixo, valor, esperado in (("\n", "40", "ATENDE"), (" ", "150", "REPROVADO")):
            with self.subTest(prefixo=prefixo, momento=valor):
                self.editar(("Regiões positivas", prefixo + LOTE + valor + ";75"))
                self.assertFalse(self.campo("Confirmei que não há").value)
                self.editar(("Confirmei que não há", True))
                antes = self.fechar()
                depois = self.reabrir()
                self.assertEqual(len(antes["interacao_lote"]), 2)
                self.assertEqual(antes["interacao_lote_flexao"]["msd_kNm"], float(valor))
                self.assertEqual(antes["situacao"], esperado)
                self.assertEqual(antes, depois)

    def test_b04_lote_invalido_nao_admite_fechamento(self):
        self.editar(("Regiões positivas", LOTE + "40;25"))
        self.editar(("Confirmei que não há", True))
        self.assertEqual(self.fechar()["situacao"], "ATENDE")
        self.editar(("Regiões positivas", LOTE + "invalido;25"))
        dados = self.fechar()
        self.assertIn("Interação em lote", " ".join(dados["pendente"]))
        self.assertEqual(dados["situacao"], "PENDENTE")
        self.assertFalse(dados["externos_confirmados"])
        self.assertFalse(dados["referencias_fechamento"]["confirmacao"])
        self.assertFalse(dados.get("cobertura_interacao_elu"))
        self.assertFalse(any(w.key.startswith("fechamento/confirmado/") and not w.disabled
                             for w in self.app.checkbox))
        self.assertEqual(dados, self.reabrir())

    def test_b04_secoes_criticas_com_prefixo_e_com_erro(self):
        self.editar(("Há cargas concentradas", True), ("Regiões positivas", LOTE + "40;25"))
        self.editar(("Seção 1 • momento", 20.), ("Seções críticas do lote", " \n" + SECOES))
        antes = self.fechar()
        depois = self.reabrir()
        self.assertEqual([s["secao_mm"] for s in antes["secoes_criticas_lote"]], [2125.])
        self.assertEqual(antes["situacao"], "ATENDE")
        self.assertTrue(antes["cobertura_secoes_criticas_lote"])
        self.assertEqual(antes, depois)
        self.editar(("Seções críticas do lote", SECOES.replace("C1;", "C2;")))
        invalido = self.fechar()
        self.assertIn("Seções críticas do lote", " ".join(invalido["pendente"]))
        self.assertEqual(invalido["situacao"], "PENDENTE")
        self.assertFalse(invalido["externos_confirmados"])
        self.assertFalse(invalido.get("cobertura_secoes_criticas_lote"))
        self.assertEqual(invalido, self.reabrir())

    def test_b05_costura_invalida_preserva_reprovacao_da_flexao(self):
        self.editar(("Verificar a armadura de costura", True),
                    ("Momento positivo máximo", 160.), ("Cortante máximo", 80.))
        valido = self.editar(("Massa específica", 2800.))
        self.assertEqual(valido["costura"]["densidade_kg_m3"], 2800.)
        flexao = next(v for v in valido["verificações"] if v["Verificação"] == "Momento positivo")
        self.assertEqual(flexao["Resultado"], "Não atende")
        dados = self.editar(("Massa específica", 2801.))
        self.assertIn("massa específica", " ".join(dados["pendente"]).lower())
        self.assertTrue(any("massa específica" in e.value.lower() for e in self.app.error))
        self.assertEqual(dados["situacao"], "REPROVADO")
        self.assertIsNone(dados["costura"])
        self.assertIn(flexao, dados["verificações"])
        self.assertTrue(any("REPROVADO" in e.value and "Momento positivo" in e.value
                            for e in self.app.error))
        self.assertEqual(dados, self.reabrir())
        self.assertEqual(valido, self.editar(("Massa específica", 2800.)))

    def test_b05_costura_invalida_impede_aprovacao_sem_outras_falhas(self):
        self.editar(("Verificar a armadura de costura", True))
        self.editar(("Massa específica", 2800.))
        self.assertEqual(self.fechar()["situacao"], "ATENDE")
        self.editar(("Massa específica", 2801.))
        dados = self.fechar()
        self.assertEqual(dados["situacao"], "PENDENTE")
        self.assertIn("massa específica", " ".join(dados["pendente"]).lower())
        self.assertTrue(dados.get("verificações"))
        self.assertTrue(all(v["Resultado"] == "Atende" for v in dados["verificações"]))
        self.editar(("Massa específica", 2800.))
        self.assertEqual(self.fechar()["situacao"], "ATENDE")
