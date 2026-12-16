"""A03 e A05. Edição posterior à importação e troca dos vínculos."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from interface_fases import BIAP, FIXA
from interacao import MODELO, MODELO_CRITICAS

APP = Path(__file__).resolve().parents[1] / "app.py"
MANUAL = "Informar flecha relativa do Robot"
CSV = "Calcular com diagramas por fase (CSV)"
REFERENCIA = "Caso sintético sem validade de projeto"


class EdicaoAposImportar(unittest.TestCase):
    def setUp(self):
        espiao = patch("streamlit.delta_generator.DeltaGenerator.download_button", return_value=False)
        self.captura = espiao.start()
        self.addCleanup(espiao.stop)
        botoes = patch("streamlit.download_button", self.captura)
        botoes.start()
        self.addCleanup(botoes.stop)
        self.app = AppTest.from_file(str(APP), default_timeout=40)
        self.rodar()

    def campo(self, prefixo):
        tipos = ("selectbox", "number_input", "checkbox", "radio", "text_input", "text_area", "button")
        return next(item for tipo in tipos for item in getattr(self.app, tipo) if item.label.startswith(prefixo))

    def arquivo(self, rotulo):
        return next(c.args[1] for c in reversed(self.captura.call_args_list) if c.args[0] == rotulo)

    def rodar(self, *entradas):
        for chave, valor in entradas:
            self.campo(chave).set_value(valor)
        self.captura.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(self.arquivo("Exportar caso em JSON"))

    def abrir(self, d):
        self.app.file_uploader[0].upload("ensaio.json", json.dumps(d).encode(), "application/json")
        self.rodar()
        self.campo("Importar caso").click()
        saida = self.rodar()
        self.assertFalse(any("preservado" in erro.value for erro in self.app.error))
        return saida

    def caso_fechado(self):
        for k in ("obra/positivo/0/msd/kN·m", "obra/negativo/0/msd/kN·m", "obra/vsd"):
            self.app.number_input(key="vm/0/" + k).set_value(0.)
        self.rodar(("Perfil de aço", "W 200 × 31,3"), ("Especificação do aço", REFERENCIA),
                   ("Pinos por estação", 2), ("A envoltória tem", "Sim, verificado à parte"),
                   ("Inserir momentos de serviço", True),
                   ("Condição construtiva", "Escorada conforme L.1.1.2 g"), ("Conferir flecha (ELS)", True))
        self.rodar(("Referência da verificação em momento negativo", "NEG-V13-rev02-ELU"),
                   ("Zero esquerdo", 120.), ("Zero direito", 6350.), ("Pós-cura de curta", 45.),
                   ("M de carga uniforme em todo o vão · Pós-cura de curta", 45.))
        self.rodar(("Confirmei que não há", True))
        for item in self.app.text_input:
            if str(item.key).startswith("fechamento/"):
                item.set_value(REFERENCIA)
        self.rodar(("Confirmei no modelo", True))
        d = self.rodar(("O responsável conferiu", True))
        self.assertEqual(d["situacao"], "ATENDE")
        self.assertEqual(self.abrir(d), d)
        self.assertEqual(self.rodar(), d)

    def test_a03_revogacao_preservada_apos_ida_e_volta(self):
        self.caso_fechado()
        revogado = self.rodar(("Confirmei no modelo", False), ("O responsável conferiu", False))
        self.assertEqual(revogado["situacao"], "PENDENTE")
        self.rodar(("Momento positivo máximo", 121.))
        retorno = self.rodar(("Momento positivo máximo", 120.))
        self.assertFalse(retorno["formulario"]["final/sem_secoes_criticas"])
        self.assertIsNone(retorno["escopo_sem_secoes_criticas"])
        retorno = self.rodar(("Confirmei que não há", True))
        self.assertEqual(retorno, revogado)
        self.assertFalse(retorno["externos_confirmados"])
        self.assertIsNone(retorno["cobertura_interacao_elu"])
        doc = Document(BytesIO(self.arquivo("Baixar memória em Word")()))
        texto = " ".join(p.text for p in doc.paragraphs)
        self.assertIn("PENDENTE", texto)
        self.assertNotIn("declaradas como atendidas", texto)
        self.assertEqual(self.abrir(retorno), retorno)
        refeito = self.rodar(("Confirmei no modelo", True), ("O responsável conferiu", True))
        self.assertEqual(refeito["situacao"], "ATENDE")

    def test_a03_edicao_e_exclusao_da_referencia(self):
        self.caso_fechado()
        for texto in ("Conferência fictícia R02", ""):
            editado = self.rodar(("Modelo e combinações", texto))
            self.assertFalse(editado["externos_confirmados"])
            self.rodar(("Momento positivo máximo", 121.))
            retorno = self.rodar(("Momento positivo máximo", 120.))
            self.assertEqual(self.campo("Modelo e combinações").value, texto)
            self.assertFalse(retorno["externos_confirmados"])
            self.assertIsNone(retorno["referencias_fechamento"]["confirmacao"])
            self.assertNotIn("rascunho_fechamento", retorno)

    def test_a03_revogacao_das_secoes_criticas_do_lote(self):
        self.rodar(("Há cargas concentradas", True), ("Regiões positivas", MODELO + "B;0;3250;6500;500"))
        self.rodar(("Seções críticas do lote", MODELO_CRITICAS + "B;3250;1625;250"))
        d = self.rodar(("Confirmei todas as seções", True))
        self.assertTrue(d["cobertura_secoes_criticas_lote"])
        self.assertEqual(self.abrir(d), d)
        self.rodar(("Confirmei todas as seções", False))
        self.rodar(("Momento positivo máximo", 121.))
        self.assertIsNone(self.rodar(("Momento positivo máximo", 120.))["cobertura_secoes_criticas_lote"])

    def test_a03_alterar_e_restaurar_flecha_exige_nova_confirmacao(self):
        self.rodar(("Conferir flecha (ELS)", True))
        self.rodar(("Como verificar a flecha", MANUAL))
        self.rodar(("Flecha relativa compatível", 5.))
        self.rodar(("Modelo/revisão", REFERENCIA))
        self.campo("Confirmar valor informado").click()
        d = self.rodar()
        self.assertIn("operacao", d["confirmacoes_els"])
        self.assertEqual(self.abrir(d), d)
        self.rodar(("Flecha relativa compatível", 6.))
        self.assertEqual(self.rodar(("Flecha relativa compatível", 5.))["confirmacoes_els"], {})

    def test_a05_trocar_vinculo_apos_importar_momentos(self):
        self.rodar(("Conferir flecha (ELS)", True))
        d = self.rodar(("M de carga uniforme em todo o vão · Pré-cura", 34.))
        self.assertEqual(self.abrir(d), d)
        novo = self.rodar(("Vínculos da viga", FIXA))
        self.assertEqual(novo["formulario"]["método_flecha"], MANUAL)
        self.assertIsNone(novo["formulario"]["final/flecha"])
        self.assertNotIn("flecha_por_momentos", novo)
        self.assertFalse(any(k.startswith("flecha_q_") for k in novo["formulario"]))
        self.assertEqual(self.abrir(novo), novo)
        self.rodar(("Como verificar a flecha", CSV))
        self.assertEqual(self.rodar(("Vínculos da viga", BIAP))["formulario"]["método_flecha"], CSV)

    def test_a05_arquivo_incompativel_ainda_e_recusado(self):
        self.rodar(("Conferir flecha (ELS)", True))
        d = self.rodar(("Vínculos da viga", FIXA))
        falso = dict(d, formulario={**d["formulario"], "método_flecha": "Calcular pelos momentos de serviço"})
        self.app.file_uploader[0].upload("invalido.json", json.dumps(falso).encode(), "application/json")
        self.rodar()
        self.campo("Importar caso").click()
        self.assertEqual(self.rodar(), d)
        self.assertTrue(any("preservado" in erro.value for erro in self.app.error))

    def test_083_aceita_caso_preserva_medida_e_define_parcela_total(self):
        self.rodar(("Conferir flecha (ELS)", True), ("A fôrma tem fixações", True))
        d = self.rodar(("M de carga uniforme em todo o vão · Pré-cura", 34.),
                       ("Maior intervalo real entre fixações", 170.))
        d["versão"] = "0.8.3"
        d["formulario"].pop("flecha/parcela")
        atual = self.abrir(d)
        self.assertEqual(atual["formulario"]["flecha/parcela"], "Total")
        self.assertEqual(self.campo("Maior intervalo real entre fixações").value, 170.)
        self.assertEqual(atual["flecha_por_momentos"], d["flecha_por_momentos"])

    def test_083_referencias_importadas_como_rascunho(self):
        self.caso_fechado()
        d = self.rodar()
        d["versão"] = "0.8.3"
        d["formulario"].pop("flecha/parcela")
        novo = self.abrir(d)
        self.assertEqual(novo["referencias_fechamento"]["referencias"],
                         d["referencias_fechamento"]["referencias"])
        self.assertIsNone(novo["cobertura_interacao_elu"])
        self.assertFalse(novo["externos_confirmados"])
        self.assertEqual(novo["situacao"], "PENDENTE")
        self.assertEqual(self.rodar(), novo)
