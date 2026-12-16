"""A opção de colaboração é uma entrada de cada lado, independente dos aceites."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "app.py"
ESQUERDA = "borda/excluir/esquerdo"
DIREITA = "borda/excluir/direito"
OPCAO = "Desprezar a colaboração na flexão • lado "


class Borda0818(TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(APP), default_timeout=60)
        self.editar()

    def editar(self, *entradas):
        for nome, valor in entradas:
            campo, = [w for w in self.app if getattr(w, "label", "").startswith(nome)]
            campo.set_value(valor)
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))

    def test_retorno_a_borda_livre_mantem_resistencia_sem_restaurar_referencia(self):
        self.editar(("Lado esquerdo", "Borda livre"), ("Pino alinhado", True),
                    ("Nervuras em relação", "Paralelas"), ("Momento positivo máximo", 337.),
                    ("Cortante máximo de cálculo", 220.))
        antes = self.editar((OPCAO + "esquerdo", True), ("Espaçamento longitudinal", 150.),
                            ("Eixo até a borda", 750.), ("Referência da verificação de costura", "R-12"))
        linha = next(v for v in antes["verificações"] if v["Verificação"] == "Momento positivo")
        self.assertEqual(linha["Resistente ou disponível"], "310,47")
        self.assertEqual(linha["Resultado"], "Não atende")
        vizinha = self.editar(("Lado esquerdo", "Viga vizinha"))
        self.assertNotIn(ESQUERDA, vizinha["formulario"])
        self.assertGreater(vizinha["entrada_mm_MPa_kNm_kN"]["largura_esq"], 0.)
        volta = self.editar(("Lado esquerdo", "Borda livre"))
        self.assertEqual(volta["formulario"]["Eixo até a borda • esquerdo (mm)"], 750.)
        self.assertTrue(volta["formulario"][ESQUERDA])
        self.assertEqual(volta["entrada_mm_MPa_kNm_kN"]["largura_esq"], 0.)
        self.assertIn(linha, volta["verificações"])
        self.assertEqual(volta["formulario"]["borda/prova"], "")
        self.assertTrue(any("lado esquerdo" in w.value and "colaboração na flexão está desprezada" in w.value
                            for w in self.app.info))

    def test_lados_independentes_e_ultima_edicao_com_cota_zero(self):
        self.editar(("Lado esquerdo", "Borda livre"), ("Lado direito", "Viga vizinha e borda"))
        self.editar((OPCAO + "direito", True))
        oculto = self.editar(("Lado esquerdo", "Sem laje"), ("Eixo até a borda • direito", 0.))
        self.assertNotIn(DIREITA, oculto["formulario"])
        self.assertNotIn(ESQUERDA, oculto["formulario"])
        volta = self.editar(("Lado esquerdo", "Borda livre"), ("Eixo até a borda • direito", 600.))
        self.assertTrue(volta["formulario"][DIREITA])
        self.assertFalse(volta["formulario"][ESQUERDA])
        self.editar((OPCAO + "direito", False), ("Lado direito", "Sem laje"))
        volta = self.editar(("Lado direito", "Viga vizinha e borda"))
        self.assertFalse(volta["formulario"][DIREITA])
        self.assertEqual(volta["entrada_mm_MPa_kNm_kN"]["largura_dir"], 600.)
