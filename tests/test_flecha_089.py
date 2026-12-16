"""E05. Trocar o método ou a parcela preserva apenas as entradas correspondentes."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from diagramas import MODELO
from fases import CONTINUA


PARCELA = "Parcela de flecha"
METODO = "Como verificar a flecha"
MANUAL = "Informar flecha relativa do Robot"
MOMENTOS = "Calcular pelos momentos de serviço"
CSV = "Calcular com diagramas por fase (CSV)"
DELTA = "Flecha relativa compatível com a combinação (mm)"
PRE, CURTA, LONGA = ["M de carga uniforme em todo o vão · " + fase
                    for fase in ("Pré", "Pós-cura de curta", "Pós-cura de longa")]


class Flecha089(TestCase):
    def setUp(self):
        self.saida = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=60)
        self.editar()
        self.editar(("Identificação da viga", "Ensaio de interface"),
                    ("Especificação do aço", "A572 Gr 50"), ("Nervuras em", "Paralelas"),
                    ("A envoltória", "Não"), ("Construção • momento positivo", 30.),
                    ("Construção • momento negativo", 0.), ("Construção • máximo", 20.),
                    ("Inserir momentos", True), ("Conferir flecha", True))
        self.editar(("Espaçamento longitudinal", 130.), ("Pré-cura no perfil", 20.),
                    ("Pós-cura de curta", 30.), ("Pós-cura de longa", 30.),
                    (PRE, 20.), (CURTA, 30.), (LONGA, 30.), ("Condição de estabilidade", CONTINUA))
        self.editar(("Referência da contenção", "Ensaio de software"), ("Confirmei que não há", True),
                    ("Confirmei no modelo", True))

    def campo(self, prefixo):
        return next(w for t in ("number_input", "radio", "selectbox", "checkbox", "text_input", "button")
                    for w in self.app.get(t) if w.label.startswith(prefixo))

    def editar(self, *pares):
        for titulo, valor in pares:
            self.campo(titulo).set_value(valor)
        self.saida.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in self.saida.call_args_list
                               if c.args[0] == "Exportar caso em JSON"))

    def fechar(self):
        for item in self.app.text_input:
            if item.key.startswith("fechamento/"):
                item.set_value("Ensaio sem validade de projeto")
        self.editar()
        return self.editar(("O responsável", True))

    def origem(self):
        self.editar(("Modelo/revisão", "ELS fictício"))
        self.campo("Confirmar valor informado").click()
        return self.editar()

    def importar(self, d):
        self.app.file_uploader[0].upload("caso.json", json.dumps(d).encode(), "application/json")
        self.editar()
        self.campo("Importar caso").click()
        volta = self.editar()
        self.assertFalse(any("preservado" in e.value for e in self.app.error))
        return volta

    def test_robot_momentos_robot_exige_origem_e_mantem_reprovacao(self):
        base = self.fechar()
        self.assertEqual(base["situacao"], "ATENDE")
        self.assertEqual(self.importar(base), base)
        novo = self.editar((METODO, MANUAL))
        self.assertIsNone(novo["formulario"][DELTA])
        self.assertTrue(any("informar a flecha" in p for p in novo["pendente"]))
        self.assertFalse(any(w.label.startswith("Confirmar valor informado") for w in self.app.button))
        self.editar((DELTA, 22.))
        self.assertEqual(self.origem()["situacao"], "REPROVADO")
        d = self.editar((METODO, MOMENTOS))
        self.assertEqual(d["flecha_por_momentos"], base["flecha_por_momentos"])
        self.assertNotIn(DELTA, d["formulario"])
        d = self.editar((METODO, MANUAL))
        self.assertEqual(d["formulario"][DELTA], 22.)
        self.assertNotIn("operacao", d["confirmacoes_els"])
        self.assertEqual(self.origem()["situacao"], "REPROVADO")
        self.assertEqual(self.fechar()["situacao"], "REPROVADO")

    def test_total_incremental_total_e_limites_independentes(self):
        total = self.editar(("Divisor do vão", 650.))
        self.assertAlmostEqual(sum(total["flecha_por_momentos"]["parcelas_mm"]), 10.471984, places=5)
        d = self.editar((PARCELA, "Incremental"))
        self.assertIsNone(d["flecha_por_momentos"])
        self.assertEqual([self.campo(k).value for k in (PRE, CURTA, LONGA)], [0.]*3)
        inc = self.editar(("Efeito lento após", "Sem efeito lento adicional a incluir"),
                          (PRE, 1.), (CURTA, 10.), (LONGA, 5.), ("Divisor do vão", 450.))
        self.assertAlmostEqual(sum(inc["flecha_por_momentos"]["parcelas_mm"]), 1.527685, places=5)
        d = self.editar((PARCELA, "Total"))
        self.assertEqual(d["flecha_por_momentos"], total["flecha_por_momentos"])
        self.assertEqual(d["criterio_flecha"]["limite_mm"], 10.)
        self.assertEqual(self.fechar()["situacao"], "REPROVADO")
        self.assertEqual(self.editar((PARCELA, "Incremental"))["flecha_por_momentos"], inc["flecha_por_momentos"])

    def test_edicao_simultanea_unidades_e_reimportacao(self):
        self.editar((PRE, 23.4), (METODO, MANUAL))
        self.editar((DELTA, 22.), (PARCELA, "Incremental"))
        self.assertIsNone(self.campo(DELTA).value)
        self.editar((DELTA, 2.), ("Unidade dos momentos", "kgf·m"))
        self.editar(("Conversão de 1 kgf", 9.80665))
        self.assertEqual(self.editar((PARCELA, "Total"))["formulario"][DELTA], 22.)
        d = self.editar((METODO, MOMENTOS))
        self.assertAlmostEqual(self.campo(PRE).value, 23400./9.80665)
        self.assertAlmostEqual(d["flecha_por_momentos"]["momentos_kNm"][0][0], 23.4)
        self.assertEqual(self.editar((PARCELA, "Incremental"))["formulario"][DELTA], 2.)
        self.assertEqual(self.importar(d)["formulario"], d["formulario"])
        self.assertIsNone(self.editar((METODO, MANUAL))["formulario"][DELTA])
        self.assertIsNone(self.editar((PARCELA, "Incremental"))["formulario"][DELTA])

    def test_csv_por_parcela_retorna_como_rascunho(self):
        self.editar((METODO, CSV))
        texto = MODELO + "aco;0;3250;0;32;8581\naco;3250;6500;32;0;8581\n"
        self.app.file_uploader[1].upload("total.csv", texto.encode(), "text/csv")
        self.editar()
        self.editar(("Origem dos diagramas", "Ensaio do ELS"))
        self.campo("Confirmar diagramas").click()
        d = self.editar()
        self.assertEqual(d["diagramas_ativos_els"]["estado"], "confirmado")
        self.assertIsNone(self.editar((PARCELA, "Incremental"))["diagramas_ativos_els"])
        csv = self.editar((PARCELA, "Total"))["diagramas_ativos_els"]
        self.assertEqual(csv, dict(csv=texto, nome="total.csv", estado="pendente"))
        self.assertIsNone(self.editar((METODO, MANUAL))["diagramas_ativos_els"])
        self.assertEqual(self.editar((METODO, CSV))["diagramas_ativos_els"], csv)
        self.campo("Remover diagramas").click()
        self.assertIsNone(self.editar()["diagramas_ativos_els"])
        self.editar((METODO, MANUAL))
        self.assertIsNone(self.editar((METODO, CSV))["diagramas_ativos_els"])
