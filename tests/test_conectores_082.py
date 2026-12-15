"""Regressões de conectores, fixações e costura com entradas pela interface."""
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "app.py"


class Conectores(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=30).run()
        self.assertFalse(self.app.exception)

    def campo(self, inicio, tipo="number_input"):
        return next(w for w in getattr(self.app, tipo) if w.label.startswith(inicio))

    def linhas(self, inicio):
        self.assertFalse(self.app.exception)
        tabela = next(d.value for d in self.app.dataframe if "Verificação" in d.value)
        return tabela[tabela["Verificação"].str.startswith(inicio)].to_dict("records")

    def conferir(self, inicio, requerido, disponivel, resultado):
        linhas = self.linhas(inicio)
        self.assertEqual(len(linhas), 1, inicio)
        linha = linhas[0]
        self.assertEqual(linha["Solicitante ou requerido"], f"{requerido:.2f}".replace(".", ","))
        self.assertEqual(linha["Resistente ou disponível"], f"{disponivel:.2f}".replace(".", ","))
        self.assertEqual(linha["Resultado"], resultado)
        if resultado == "Não atende":
            self.assertFalse(self.app.success)
            self.assertTrue(any(inicio in erro.value for erro in self.app.error))

    def test_A01_resistencia_automatica_na_secao_com_carga_concentrada(self):
        self.campo("Perfil de aço", "selectbox").select("W 200 × 19,3")
        self.campo("Nervuras em relação", "radio").set_value("Paralelas")
        self.campo("Vão da viga").set_value(6000.)
        self.campo("Momento positivo máximo").set_value(110.)
        self.campo("Cortante máximo").set_value(125.)
        self.campo("Primeira estação").set_value(125.)
        self.campo("Pino alinhado", "checkbox").check()
        self.campo("Há cargas concentradas", "checkbox").check().run()
        self.campo("Seção 1 • x").set_value(600.)
        self.campo("Seção 1 • momento").set_value(75.).run()
        # Zx = 190,6 cm³, abaixo do limite 1,5 Wx. Há 12 pinos até o pico.
        resistencia = self.campo("Ma,Rd do perfil isolado para FLA")
        self.assertTrue(resistencia.disabled)
        self.assertAlmostEqual(resistencia.value, 190600 * 345 / 1.1e6, delta=.005)
        self.conferir("Conectores até x = 600", 4, 2, "Não atende")
        self.campo("fy do perfil").set_value(250.).run()
        self.assertAlmostEqual(self.campo("Ma,Rd do perfil").value, 190600 * 250 / 1.1e6, delta=.005)
        self.conferir("Conectores até x = 600", 6, 2, "Não atende")

    def test_A02_fixacoes_pelo_maior_intervalo_real(self):
        self.campo("Vão da viga").set_value(8000.)
        self.campo("Pinos por estação", "selectbox").select(2)
        xs = [x for x in range(100, 8000, 305) if x != 710]
        self.campo("Posições das estações", "text_area").set_value(";".join(map(str, xs))).run()
        self.conferir("Fixações da fôrma", 610, 450, "Não atende")
        self.campo("A fôrma tem fixações", "checkbox").check().run()
        self.assertIsNone(self.campo("Maior intervalo real entre fixações").value)
        self.assertFalse(self.linhas("Fixações da fôrma"))
        self.assertTrue(any("fixações" in aviso.value for aviso in self.app.warning))
        self.campo("Maior intervalo real entre fixações").set_value(400.).run()
        self.conferir("Fixações da fôrma", 400, 450, "Atende")
        self.campo("A fôrma tem fixações", "checkbox").uncheck().run()
        self.conferir("Fixações da fôrma", 610, 450, "Não atende")

    def test_A03_lista_regular_preserva_a_verificacao_de_costura(self):
        self.campo("Vão da viga").set_value(8000.)
        self.campo("Pinos por estação", "selectbox").select(2)
        self.campo("Verificar a armadura de costura", "checkbox").check().run()
        referencia = self.linhas("Costura")
        self.assertEqual(len(referencia), 2)
        self.assertIn("Não atende", [r["Resultado"] for r in referencia])
        xs = range(100, 8000, 305)
        self.campo("Posições das estações", "text_area").set_value(";".join(map(str, xs))).run()
        self.assertEqual(self.linhas("Costura"), referencia)
        self.assertFalse(self.app.success)
        self.assertTrue(any("Costura" in erro.value for erro in self.app.error))
        irregular = ";".join(str(x) for x in xs if x != 710)
        self.campo("Posições das estações", "text_area").set_value(irregular).run()
        self.assertFalse(self.linhas("Costura"))
        self.assertTrue(any("Costura com passo variável" in aviso.value for aviso in self.app.warning))

    def test_A07_pino_sobre_alma_acompanha_borda_livre(self):
        self.campo("Vão da viga").set_value(9000.)
        self.campo("Lado esquerdo", "selectbox").select("Borda livre").run()
        self.campo("Menor distância do eixo").set_value(300.)
        self.campo("Pino alinhado", "checkbox").check().run()
        self.campo("Eixo até a borda").set_value(100.).run()
        distancia = self.campo("Menor distância do eixo")
        self.assertTrue(distancia.disabled)
        self.assertEqual(distancia.value, 100.)
        self.conferir("Borda • distância do stud", 114, 100, "Não atende")
        self.campo("Eixo até a borda").set_value(114.).run()
        self.conferir("Borda • distância do stud", 114, 114, "Atende")

    def test_A08_ocupacao_no_fundo_independe_da_largura_media(self):
        self.campo("Vão da viga").set_value(9000.)
        self.campo("Pinos por estação", "selectbox").select(2)
        self.campo("Nervuras em relação", "radio").set_value("Paralelas")
        self.campo("Largura da nervura bF", "selectbox").select("Calcular pelas cotas do trapézio").run()
        self.campo("Largura livre no fundo").set_value(100.)
        self.campo("Largura livre no topo").set_value(170.)
        self.campo("Espaçamento transversal").set_value(130.).run()
        self.conferir("Largura útil da nervura", 126, 135, "Atende")
        self.conferir("Ocupação transversal pelos fustes", 149, 165, "Atende")
        self.conferir("Ocupação no fundo da nervura", 149, 100, "Não atende")
        self.campo("Largura da nervura bF", "selectbox").select("Automático pelo modelo").run()
        self.conferir("Ocupação no fundo da nervura", 149, 134, "Não atende")
