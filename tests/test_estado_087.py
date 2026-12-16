"""C05 e C06. Conferir o resultado, o formulário e o JSON efetivamente exportado."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import VERSAO, VINCULO, ler_caso
from diagramas import MODELO
from interface_fases import BIAP, FIXA
from servico import FIXO, LIMITE_MM, PROPORCIONAL


class Estado087(unittest.TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=40)
        self.rodar()

    def campo(self, prefixo):
        return next(item for tipo in ("number_input", "text_input", "checkbox", "selectbox", "radio", "button")
                    for item in self.tela.get(tipo) if item.label.startswith(prefixo))

    def rodar(self, *campos):
        for prefixo, valor in campos:
            self.campo(prefixo).set_value(valor)
        self.baixar.reset_mock()
        self.tela.run()
        self.assertFalse(self.tela.exception)
        return json.loads(next(c.args[1] for c in self.baixar.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def importar(self, caso):
        self.tela.file_uploader[0].set_value(("ensaio.json", json.dumps(caso).encode(), "application/json"))
        self.rodar()
        self.campo("Importar caso").click()
        d = self.rodar()
        self.assertFalse(any("preservado" in e.value for e in self.tela.error))
        return d

    def preparar(self, divisor):
        self.rodar(("Identificação da viga", "Ensaio fictício C05/C06"),
                   ("Especificação do aço", "Ensaio sintético"), ("Momento positivo máximo", 136.71),
                   ("Confirmei que não", True), ("Inserir momentos", True), ("Conferir flecha", True),
                   ("Nervuras em relação", "Paralelas"), ("A envoltória", "Não"),
                   ("Condição construtiva", "Escorada conforme L.1.1.2 g"),
                   ("Construção • momento positivo", 0.), ("Construção • momento negativo", 0.),
                   ("Construção • máximo", 0.))
        self.rodar(("Espaçamento longitudinal", 100.), ("Pós-cura de curta", 59.),
                   ("Como verificar a flecha", "Informar flecha relativa do Robot"))
        self.rodar(("Flecha relativa compatível", 12.6), ("Divisor do vão", divisor))
        return self.confirmar()

    def confirmar(self):
        self.rodar(("Modelo/revisão", "Ensaio fictício de serviço"))
        self.campo("Confirmar valor informado").click()
        self.rodar()
        for item in self.tela.text_input:
            if item.key.startswith("fechamento/"):
                item.set_value("Conferência simulada")
        self.rodar()
        return self.rodar(("O responsável", True), ("Confirmei no modelo", True))

    def test_c05_somente_versao_atual_restaura_as_confirmacoes(self):
        ok = self.preparar(350.)
        self.assertEqual(ok["situacao"], "ATENDE")
        self.assertEqual(self.importar(ok), ok)
        for versao in (None, "DESCONHECIDA", "0.8.7", "0.8.6", "0.8.5"):
            with self.subTest(versao=versao):
                antigo = dict(ok)
                if versao is None:
                    del antigo["versão"]
                else:
                    antigo["versão"] = versao
                novo = self.importar(antigo)
                self.assertEqual(novo["versão"], VERSAO)
                self.assertEqual(novo["formulario"], {**ok["formulario"], "final/sem_secoes_criticas":False})
                self.assertIsNone(novo["escopo_sem_secoes_criticas"])
                self.assertEqual(novo["situacao"], "PENDENTE")
                self.assertFalse(novo["externos_confirmados"])
                self.assertIsNone(novo["cobertura_interacao_elu"])
                self.assertEqual(novo["confirmacoes_els"], {})
                self.assertIsNone(novo["referencias_fechamento"]["confirmacao"])
                self.assertEqual(novo["referencias_fechamento"]["referencias"],
                                 ok["referencias_fechamento"]["referencias"])
                self.assertEqual(self.campo("Modelo/revisão").value, "Ensaio fictício de serviço")
                self.assertEqual(self.rodar(), novo)
        self.campo("Confirmar valor informado").click()
        d = self.rodar()
        self.assertFalse(d["externos_confirmados"])
        self.assertEqual(d["referencias_fechamento"]["referencias"], ok["referencias_fechamento"]["referencias"])
        self.rodar(("Confirmei que não há", True))
        self.assertEqual(self.rodar(("O responsável", True), ("Confirmei no modelo", True)), ok)

    def test_c05_versao_ausente_preserva_entradas_recentes(self):
        self.rodar(("A fôrma tem fixações", True))
        d = self.rodar(("Maior intervalo real entre fixações", 170.))
        del d["versão"]
        self.assertEqual(ler_caso(json.dumps(d).encode())[0], d["formulario"])
        self.assertEqual(self.importar(d)["formulario"], d["formulario"])

    def test_c05_csv_e_flechas_manuais_precisam_nova_origem(self):
        self.rodar(("Conferir flecha", True), ("Verificar flecha durante", True))
        self.rodar(("Como verificar a flecha", "Calcular com diagramas por fase (CSV)"),
                   ("Flecha relativa na concretagem", 5.), ("Limite de flecha na concretagem", 20.))
        csv = MODELO + "aco;0;3250;0;32;8581\naco;3250;6500;32;0;8581\n"
        self.tela.file_uploader[1].set_value(("els.csv", csv.encode(), "text/csv"))
        self.rodar(("Modelo/revisão", "Obra fictícia"))
        self.rodar(("Origem dos diagramas", "Modelo fictício"))
        self.campo("Confirmar diagramas").click()
        self.rodar()
        self.campo("Confirmar valor informado").click()
        d = self.rodar()
        self.assertIn("obra", d["confirmacoes_els"])
        self.assertEqual(d["diagramas_ativos_els"]["estado"], "confirmado")
        d["versão"] = "0.8.6"
        novo = self.importar(d)
        self.assertEqual(novo["confirmacoes_els"], {})
        self.assertEqual(novo["diagramas_ativos_els"], dict(csv=csv, nome="els.csv", estado="pendente"))
        self.assertIsNone(novo.get("resultado_diagramas_els"))
        self.assertEqual(self.campo("Origem dos diagramas").value, "Modelo fictício")
        self.assertEqual(self.campo("Modelo/revisão").value, "Obra fictícia")
        self.assertEqual(self.rodar(), novo)

    def test_c06_editar_divisor_no_engaste_nao_aprova_biapoiada(self):
        base = self.preparar(555.)
        self.assertEqual(base["situacao"], "REPROVADO")
        self.assertEqual(self.importar(base), base)
        self.rodar((VINCULO, FIXA))
        engaste = self.rodar(("Divisor do vão", 200.))
        self.assertEqual(engaste["criterio_flecha"]["limite_mm"], 32.5)
        volta = self.rodar((VINCULO, BIAP))
        self.assertEqual(volta["criterio_flecha"], base["criterio_flecha"])
        self.assertFalse(volta["externos_confirmados"])
        self.rodar(("Confirmei que não", True))
        conferido = self.confirmar()
        self.assertEqual(conferido["situacao"], "REPROVADO")
        self.assertEqual(conferido["formulario"], base["formulario"])
        self.assertEqual(self.rodar((VINCULO, FIXA))["criterio_flecha"], engaste["criterio_flecha"])

    def test_c06_limite_fixo_alternativo_e_vao_por_vinculo(self):
        self.rodar(("Conferir flecha", True))
        self.rodar(("Divisor do vão", 475.))
        self.rodar(("Critério do limite", FIXO))
        base = self.rodar((LIMITE_MM, 13.))
        self.assertEqual(self.importar(base), base)
        fixa = self.rodar((VINCULO, FIXA))
        self.assertEqual(fixa["criterio_flecha"], dict(tipo=PROPORCIONAL, divisor=350., limite_mm=6500/350))
        self.rodar(("Divisor do vão", 275.))
        self.rodar(("Vão da viga", 6000.))
        self.rodar(("Critério do limite", FIXO))
        engaste = self.rodar((LIMITE_MM, 17.))
        volta = self.rodar((VINCULO, BIAP))
        self.assertEqual(volta["criterio_flecha"], dict(base["criterio_flecha"], pendente=True))
        self.assertEqual(self.rodar(("Critério do limite", PROPORCIONAL))["criterio_flecha"]["divisor"], 475.)
        # A edição final pode chegar no mesmo evento da seleção de outro vínculo.
        troca = self.rodar(("Divisor do vão", 444.), (VINCULO, FIXA))
        self.assertEqual(troca["criterio_flecha"], engaste["criterio_flecha"])
        self.assertEqual(self.rodar((VINCULO, BIAP))["criterio_flecha"]["divisor"], 444.)
        antigo = self.importar({**base, "versão": "0.8.6"})
        self.assertTrue(antigo["criterio_flecha"]["pendente"])
        self.assertEqual(antigo["criterio_flecha"]["limite_mm"], 13.)
