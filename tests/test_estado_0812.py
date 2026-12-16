"""Alternativas de montagem, costura e seções críticas nos JSON baixados da interface."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import ESPESSURA_MBP, VINCULO
from interface_fases import FIXA


APP = Path(__file__).resolve().parents[1] / "app.py"
ORIENTACAO = "Nervuras em relação"
DECK = "Steel deck"
MBP = "MBP • SD-50/915"
METFORM = "Metform • MF 50"
CARGAS = "Há cargas concentradas"
SECOES = "Número de seções"
UNIDADE = "Unidade dos momentos"


class Estado0812(TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(APP), default_timeout=60)
        self.inicial = self.editar()

    def campo(self, nome):
        return next(w for tipo in ("selectbox", "radio", "number_input", "checkbox", "button")
                    for w in self.app.get(tipo) if w.label.startswith(nome))

    def editar(self, *pares):
        for nome, valor in pares:
            self.campo(nome).set_value(valor)
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        caso = json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))
        self.assertEqual(caso["formulario"], self.app.session_state["ultimo_formulario"])
        return caso

    def abrir(self, caso):
        self.app.file_uploader[0].clear().upload("ensaio.json", json.dumps(caso).encode(), "application/json")
        self.editar()
        self.campo("Importar caso").click()
        return self.editar()

    def test_orientacao_nao_aumenta_o_numero_de_pinos(self):
        inicial = self.editar(("Perfil de aço", "W 200 × 22,5"), ("fy do perfil", 250.),
                              ("Uma estação", 2), ("Posição do stud", "Deslocado do centro"))
        antes = self.editar(("Desvio do eixo do stud", 10.))
        self.assertEqual(antes["total_pinos_instalados"], inicial["total_pinos_instalados"])
        paralela = self.editar((ORIENTACAO, "Paralelas"))
        self.assertNotIn("Uma estação a cada quantas nervuras?", paralela["formulario"])
        self.editar(("Espaçamento longitudinal", 190.), (ORIENTACAO, "Perpendiculares"))
        self.assertTrue(any("recuperados" in x.value for x in self.app.info))
        self.assertEqual(self.editar(), antes)
        self.editar((ORIENTACAO, "Paralelas"))
        self.assertEqual(self.campo("Espaçamento longitudinal").value, 190.)

    def test_deck_espessura_geometria_e_importacao(self):
        self.editar(("Largura da nervura", "Informar bF do projeto"))
        antes = self.editar(("Largura bF adotada", 100.), (ESPESSURA_MBP, 1.25))
        outro = self.editar((DECK, METFORM))
        self.assertNotIn(ESPESSURA_MBP, outro["formulario"])
        self.assertNotIn("bF_manual/" + MBP, outro["formulario"])
        rejeitado = dict(outro, formulario={**outro["formulario"], ESPESSURA_MBP: 1.25})
        self.assertEqual(self.abrir(rejeitado), outro)
        self.assertTrue(any("preservado" in x.value for x in self.app.error))
        self.assertEqual(self.editar((DECK, MBP)), antes)
        self.editar((DECK, "MBP • SD-75/795"))
        self.editar((ESPESSURA_MBP, .8))
        self.assertEqual(self.editar((DECK, MBP)), antes)
        self.assertEqual(self.abrir(outro), outro)
        self.assertEqual(self.editar((DECK, MBP)), self.inicial)
        self.assertEqual(self.abrir(antes), antes)

    def test_costura_da_viga_interna_volta_com_a_area_insuficiente(self):
        opcao = "Verificar a armadura de costura"
        self.editar((opcao, True))
        antes = self.editar(("Área superior", 40.), ("fy da armadura", 500.), ("Massa específica", 2450.))
        oculto = self.editar(("Lado esquerdo", "Borda livre"))
        self.assertFalse(any(k.startswith(opcao) for k in oculto["formulario"]))
        self.assertEqual(self.editar(("Lado esquerdo", "Viga vizinha")), antes)
        self.assertTrue(any("costura recuperados" in x.value for x in self.app.info))
        self.editar((opcao, False))
        self.assertEqual(self.editar((opcao, True)), antes)
        self.editar((ORIENTACAO, "Paralelas"))
        self.assertEqual(self.editar((ORIENTACAO, "Perpendiculares")), antes)

    def test_secoes_preservam_a_ultima_edicao_e_a_unidade_ao_reduzir(self):
        self.editar((CARGAS, True), ("Cortante máximo", 120.))
        self.editar((SECOES, 2), ("Seção 1 • x", 5400.), ("Seção 1 • momento", 60.))
        antes = self.editar(("Seção 2 • x", 900.), ("Seção 2 • momento", 100.))
        uma = self.editar((SECOES, 1))
        self.assertNotIn("mcrit1kN·m", uma["formulario"])
        self.assertEqual(self.editar((SECOES, 2)), antes)
        self.assertTrue(any("Seções críticas" in x.value and "recuperadas" in x.value for x in self.app.info))
        self.editar(("Seção 2 • x", 950.), ("Seção 2 • momento", 101.), (SECOES, 0), (UNIDADE, "kgf·m"))
        self.editar((CARGAS, False))
        self.editar((CARGAS, True))
        duas = self.editar((SECOES, 2))["formulario"]
        self.assertEqual(duas["mcrit1kgf·m"], 10100.)
        self.assertEqual(self.campo("Seção 2 • x").value, 950.)

    def test_criticas_de_engaste_nao_recebem_valores_da_biapoiada(self):
        self.editar((CARGAS, True))
        self.editar((SECOES, 2))
        self.editar((SECOES, 1))
        self.editar((VINCULO, FIXA))
        self.editar((CARGAS, True))
        qtd = "Seções com cargas concentradas"
        self.editar((qtd, 2))
        self.assertIsNone(self.campo("Carga 2 • momento").value)
        self.editar(("Carga 2 • x", 1200.), ("Carga 2 • momento", 54.))
        self.editar((qtd, 1))
        self.editar((UNIDADE, "kgf·m"))
        dados = self.editar((qtd, 2))["formulario"]
        self.assertEqual(dados["final/crit/1/x"], 1200.)
        self.assertEqual(dados["final/crit/1/m/kgf·m"], 5400.)
