"""A01 e A03. Um rascunho por vínculo e leitura de planilhas e arquivos."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, VERSAO, ler_caso
from diagramas import MODELO as MODELO_ELS, ler_diagramas
from fases import TRACIONADA
from interacao import MODELO, MODELO_CRITICAS, ler_regioes
from interface_fases import BIAP, FIXA

APP = Path(__file__).resolve().parents[1] / "app.py"
CSV = "Calcular com diagramas por fase (CSV)"
ROBOT = "Informar flecha relativa do Robot"
LOTE = MODELO+"F1;0;3250;6500;350\rF2;0;3000;6500;375"
DIAGRAMA = MODELO_ELS+"aco;0;3250;0;30;8581\raco;3250;6500;30;0;8581"


class Estado(unittest.TestCase):
    def setUp(self):
        self.captura = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(APP), default_timeout=40)
        self.editar()

    def campo(self, label):
        tipos = ("selectbox", "number_input", "checkbox", "radio", "text_input", "text_area", "button")
        return next(w for tipo in tipos for w in getattr(self.app, tipo) if w.label.startswith(label))

    def editar(self, *valores):
        for nome, valor in valores:
            self.campo(nome).set_value(valor)
        self.captura.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in self.captura.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def abrir(self, obj):
        self.app.file_uploader[0].upload("teste.json", json.dumps(obj).encode(), "application/json")
        self.editar()
        self.campo("Importar caso").click()
        d = self.editar()
        self.assertFalse(any("preservado" in e.value for e in self.app.error))
        return d

    def test_a01_troca_nao_apaga_reprovacoes_nem_restabelece_confirmacoes(self):
        self.editar(("Vão da viga",13000.), ("Momento positivo máximo",420.), ("Cortante máximo",650.),
                    ("Conferir flecha (ELS)",True), ("Inserir momentos de serviço",True),
                    ("Inserir cargas por área",True),("Confirmei que não há seções", True))
        self.editar(("Como verificar a flecha",ROBOT), ("Pré-cura no perfil",45.), ("Pós-cura de curta",22.),
                    ("Pós-cura de longa",36.), ("Operação • Permanente", 4.78))
        self.editar(("Flecha relativa compatível",50.))
        self.editar(("Modelo/revisão", "Teste sintético M1"))
        self.campo("Confirmar valor").click()
        original = self.editar()
        self.assertIn("operacao",original["confirmacoes_els"])
        self.assertEqual(original,self.abrir(original))
        self.editar(("Vínculos da viga",FIXA))
        self.editar(("Momento positivo máximo",189.),("Cortante máximo",136.),("Flecha relativa compatível",9.))
        retorno = self.editar(("Vínculos da viga",BIAP))
        self.assertEqual(retorno["situacao"],"REPROVADO")
        self.assertEqual(retorno["momentos_ELS_kNm"], [45.,22.,36.])
        self.assertEqual(retorno["utilização_ELU_viga"], original["utilização_ELU_viga"])
        self.assertEqual(retorno["cargas_area_entradas"]["oper_cp"], 4.78)
        self.assertFalse(retorno["confirmacoes_els"])
        self.assertFalse(retorno["formulario"]["final/sem_secoes_criticas"])
        self.assertEqual(self.campo("Flecha relativa compatível").value,50.)
        self.assertEqual(self.editar(), retorno)
        engastada = self.editar(("Vínculos da viga",FIXA))
        self.assertEqual(engastada["formulario"]["final/positivo/kN·m"],189.)
        self.assertEqual(engastada["formulario"]["final/vsd"],136.)
        self.assertEqual(engastada["formulario"]["final/flecha"],9.)
        self.assertEqual(self.abrir(retorno), retorno)

    def test_a01_momentos_e_lotes_isolados_ao_converter_unidades(self):
        self.editar(("Há cargas concentradas",True),("Regiões positivas",LOTE),
                    ("Conferir flecha (ELS)",True),("Momento máximo no meio",False))
        self.editar(("Momento positivo máximo",230.),("Cortante máximo",300.),("Seção 1 • momento",111.),
                    ("Seções críticas do lote",MODELO_CRITICAS+"F1;3250;2000;90"),
                    ("M de carga uniforme em todo o vão · Pré-cura",52.),("Distância do apoio esquerdo",3000.))
        outro = self.editar(("Vínculos da viga",FIXA))
        self.assertFalse(outro["regioes_positivas_elu"])
        self.editar(("Unidade dos momentos","kgf·m"), ("Regiões positivas",MODELO+"C;200;3250;6200;70"))
        self.editar(("Conversão de 1 kgf",9.80665))
        d = self.editar(("Vínculos da viga",BIAP))
        self.assertEqual(d["regioes_positivas_elu"],LOTE)
        self.assertTrue(d["secoes_criticas_lote_csv"].endswith("F1;3250;2000;90"))
        self.assertEqual(self.campo("Distância do apoio esquerdo").value,3000.)
        self.assertAlmostEqual(self.campo("Seção 1 • momento").value,111000/9.80665)
        self.assertAlmostEqual(self.campo("M de carga uniforme em todo o vão · Pré-cura").value,52000/9.80665)
        self.assertAlmostEqual(self.campo("Momento positivo máximo").value,230000/9.80665)
        self.assertEqual(d, self.editar())
        self.assertEqual(self.editar(("Vínculos da viga",FIXA))["regioes_positivas_elu"], MODELO+"C;200;3250;6200;70")

    def test_a01_apoio_com_edicao_simultanea_e_troca_de_vao(self):
        self.editar(("Vínculos da viga",FIXA))
        self.editar(("Momento negativo • apoio esquerdo",130.))
        self.editar(("Condição de estabilidade • Momento negativo",TRACIONADA))
        self.editar(("Lb entre contenções efetivas",500.))
        for k, v in [("m2",-113.), ("mcl",-121.5)]:
            self.app.number_input(key=f"vm/0/final/esquerdo/{k}/kN·m").set_value(v)
        self.editar(("Momento positivo máximo",123.), ("Vínculos da viga",BIAP))
        self.editar(("Unidade dos momentos","kgf·m"))
        campos = self.editar(("Vínculos da viga",FIXA))["formulario"]
        self.assertEqual(campos["final/positivo/kgf·m"],12300.)
        self.assertEqual(campos["final/esquerdo/m2/kgf·m"],-11300.)
        self.assertEqual(campos["final/esquerdo/mcl/kgf·m"],-12150.)
        self.editar(("Vínculos da viga",BIAP))
        self.editar(("Vão da viga",8500.))
        campos = self.editar(("Vínculos da viga",FIXA))["formulario"]
        self.assertIsNone(campos["final/esquerdo/m2/kgf·m"])
        self.assertIsNone(campos["final/esquerdo/mcl/kgf·m"])

    def test_a01_csv_preservado_como_rascunho_ao_voltar(self):
        self.editar(("Conferir flecha (ELS)",True))
        self.editar(("Como verificar a flecha",CSV))
        next(w for w in self.app.file_uploader if w.label.startswith("Diagramas")).upload(
            "teste.csv", DIAGRAMA.encode(), "text/csv")
        self.editar()
        self.editar(("Origem dos diagramas","Referência de ensaio"))
        self.campo("Confirmar diagramas").click()
        self.assertEqual(self.editar()["diagramas_ativos_els"]["estado"],"confirmado")
        self.assertIsNone(self.editar(("Vínculos da viga",FIXA))["diagramas_ativos_els"])
        d = self.editar(("Vínculos da viga",BIAP))
        self.assertEqual(d["diagramas_ativos_els"]["csv"],DIAGRAMA)
        self.assertEqual(d["diagramas_ativos_els"]["estado"],"pendente")
        self.assertEqual(d,self.editar())

    def test_a03_identificacao_colada_e_arquivo_legado(self):
        d = self.editar(("Identificação da viga","V-205\tELU 3+4"), ("Regiões positivas",LOTE))
        self.assertEqual(d["viga"],"V-205 ELU 3+4")
        self.assertEqual(self.abrir(d),d)
        d["versão"] = "0.8.4"
        d["formulario"]["Identificação da viga ou combinação"] = "V-205\tELU 3+4"
        self.assertEqual(self.abrir(d)["viga"],"V-205 ELU 3+4")


class Leitura(unittest.TestCase):
    def test_a03_cr_lf_e_crlf_e_formatos_invalidos(self):
        for separador in ("\r", "\r\n", "\n"):
            self.assertEqual(len(ler_regioes(LOTE.replace("\r",separador),6500)),2)
            self.assertEqual(len(ler_diagramas(DIAGRAMA.replace("\r",separador),6500)["aco"]),2)
        with self.assertRaisesRegex(ValueError,"CSV inválido"):
            ler_regioes(MODELO+'"F1;0;3200;6500;200',6500)
        with self.assertRaisesRegex(ValueError,"CSV inválido"):
            ler_diagramas(MODELO_ELS+"a"*140_000,6500)
        with self.assertRaisesRegex(ValueError,"inválido"):
            ler_caso(json.dumps({"formato":FORMATO,"versão":VERSAO,"formulario":{"texto":"A\x00B"}}))
