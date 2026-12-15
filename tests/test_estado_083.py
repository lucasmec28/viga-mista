"""F10 e F11. A identidade do caso deve sobreviver à troca de unidade e à rejeição do JSON."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from diagramas import MODELO as DIAGRAMA
from fases import TRACIONADA
from fechamento import ESTUDO, MODO
from interacao import MODELO, MODELO_CRITICAS
from interface_fases import FIXA

APP = Path(__file__).resolve().parents[1] / "app.py"
UNIDADE = "Unidade dos momentos"
FATOR = "Conversão de 1 kgf para N"
LOTE = MODELO + "B;0;3250;6500;500\n"


class Estado(unittest.TestCase):
    def setUp(self):
        espiao = patch("streamlit.download_button", wraps=st.download_button)
        self.baixar = espiao.start()
        self.addCleanup(espiao.stop)
        self.app = AppTest.from_file(str(APP), default_timeout=40)
        self.rodar()

    def campo(self, tipo, titulo):
        return next(w for w in getattr(self.app, tipo) if w.label.startswith(titulo))

    def mudar(self, tipo, titulo, valor):
        self.campo(tipo, titulo).set_value(valor)

    def rodar(self):
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))

    def importar(self, d):
        self.app.file_uploader[0].upload("caso.json", json.dumps(d).encode(), "application/json")
        self.rodar()
        self.campo("button", "Importar caso").click()
        return self.rodar()

    def test_f10_momentos_de_servico_obra_secao_critica_e_fator(self):
        self.mudar("selectbox", MODO, ESTUDO)
        self.mudar("number_input", "Momento positivo máximo", 400.)
        self.mudar("checkbox", "Inserir momentos de serviço", True)
        self.mudar("checkbox", "Conferir flecha (ELS)", True)
        self.mudar("checkbox", "Há cargas concentradas", True)
        self.mudar("text_area", "Regiões positivas", LOTE)
        self.rodar()
        for rotulo, valor in [("Pós-cura de curta",75.), ("M de carga uniforme",35.),
                              ("M de carga concentrada",21.5), ("Seção 1 • momento",137.),
                              ("Construção • momento positivo",55.5)]:
            self.mudar("number_input", rotulo, valor)
        d = self.rodar()
        self.mudar("radio", UNIDADE, "kgf·m")
        k = self.rodar()
        self.assertEqual(k["formulario"]["msdkgf·m"], 40000.)
        self.assertEqual(k["formulario"]["obra/positivo/0/msd/kgf·m"], 5550.)
        self.assertEqual(k["formulario"]["mcrit0kgf·m"], 13700.)
        self.assertEqual(k["momentos_ELS_kNm"], [0.,75.,0.])
        self.assertEqual(k["flecha_por_momentos"], d["flecha_por_momentos"])
        self.assertEqual(k["regioes_positivas_elu"], LOTE.strip())
        self.mudar("selectbox", FATOR, 9.80665)
        convertido = self.rodar()
        self.assertAlmostEqual(convertido["formulario"]["msdkgf·m"], 400000/9.80665)
        self.assertEqual(convertido["entrada_mm_MPa_kNm_kN"], d["entrada_mm_MPa_kNm_kN"])
        self.assertEqual(self.importar(convertido), convertido)
        self.mudar("radio", UNIDADE, "kN·m")
        self.assertEqual(self.rodar(), d)
        self.mudar("radio", UNIDADE, "kgf·m")
        self.rodar()
        self.mudar("number_input", "Momento positivo máximo", 32000.)
        self.mudar("selectbox", FATOR, 10.)
        self.rodar()
        self.mudar("radio", UNIDADE, "kN·m")
        self.assertAlmostEqual(self.rodar()["formulario"]["msdkN·m"], 32000*9.80665/1000)

    def test_f10_apoios_e_diagrama_assinado(self):
        self.mudar("selectbox", "Vínculos da viga", FIXA)
        self.mudar("checkbox", "Inserir momentos de serviço", True)
        self.rodar()
        self.mudar("checkbox", "Inserir momentos de serviço", True)
        self.mudar("number_input", "Momento negativo • apoio esquerdo", 125.)
        self.rodar()
        self.mudar("selectbox", "Condição de estabilidade • Momento negativo", TRACIONADA)
        self.rodar()
        for k,x in [("final/esquerdo/m2/",-108.), ("final/esquerdo/mcl/",55.),
                    ("els/apoio/esquerdo/pre/",-12.), ("els/apoio/esquerdo/pos/",-34.)]:
            self.app.number_input(key="vm/0/"+k+"kN·m").set_value(x)
        d = self.rodar()
        self.mudar("radio", UNIDADE, "kgf·m")
        k = self.rodar()["formulario"]
        self.assertEqual(k["final/esquerdo/m2/kgf·m"], -10800.)
        self.assertEqual(k["final/esquerdo/mcl/kgf·m"], 5500.)
        self.assertEqual(k["els/apoio/esquerdo/pos/kgf·m"], -3400.)
        self.assertIsNone(k["final/positivo/kgf·m"])
        self.mudar("radio", UNIDADE, "kN·m")
        self.assertEqual(self.rodar(), d)

    def test_f10_ao_ocultar_trecho_importado_descarta_valores_anteriores(self):
        self.mudar("number_input", "Construção • momento positivo", 90.)
        self.rodar()
        self.mudar("selectbox", "Condição de estabilidade • Construção • momento positivo",
                   "MRd do perfil verificado no projeto")
        self.rodar()
        self.mudar("number_input", "MRd do aço incluindo", 125.)
        d = self.rodar()
        self.assertEqual(self.importar(d), d)
        self.mudar("number_input", "Construção • momento positivo", 0.)
        self.rodar()
        self.mudar("number_input", "Construção • momento positivo", 60.)
        self.rodar()
        self.mudar("selectbox", "Condição de estabilidade • Construção • momento positivo",
                   "MRd do perfil verificado no projeto")
        self.assertIsNone(self.rodar()["formulario"]["obra/positivo/0/mrd/kN·m"])

    def test_f11_recusa_preserva_ate_conteudo_nao_importado(self):
        self.mudar("selectbox", MODO, ESTUDO)
        self.mudar("text_area", "Regiões positivas", LOTE)
        self.mudar("text_area", "Posições das estações", " ".join(map(str, range(100,6500,305))))
        self.mudar("checkbox", "Inserir cargas por área", True)
        self.rodar()
        self.mudar("number_input", "Construção • Permanente (kN/m²)", 5.)
        self.rodar()
        self.mudar("checkbox", "Confirmei no modelo", True)
        d = self.rodar()
        self.assertGreater(d["utilização_ELU_viga"], 1.59)
        self.assertEqual(d["conversao_cargas_area"]["linhas"][0]["linear_kNm"], 8.125)
        for invalido in (
            dict(d, formulario={**d["formulario"],"Pinos por estação transversal":7}),
            dict(d, formulario={**d["formulario"],"extra":True}),
            dict(d, cargas_area_entradas={"obra_cp":"x"}),
            dict(d, regioes_positivas_elu=["inválido"]),
        ):
            with self.subTest(caso=invalido.get("cargas_area_entradas")):
                self.assertEqual(self.importar(invalido), d)
                self.assertTrue(any("preservado" in m.value for m in self.app.error))
                self.assertEqual(self.campo("text_area", "Regiões positivas").value, LOTE)
        valido = dict(d, formulario={**d["formulario"], "msdkN·m": 267.})
        self.assertEqual(self.importar(valido)["entrada_mm_MPa_kNm_kN"]["msd"], 267.)

    def test_f11_csv_confirmado_fechamento_e_quebra_de_linha(self):
        self.mudar("text_input","Especificação do aço","Perfil do ensaio / R01")
        self.mudar("checkbox", "Há cargas concentradas", True)
        self.mudar("text_area", "Regiões positivas", LOTE)
        self.mudar("checkbox", "Conferir flecha (ELS)", True)
        self.rodar()
        self.mudar("radio", "Como verificar a flecha", "Calcular com diagramas por fase (CSV)")
        self.mudar("text_area", "Seções críticas do lote", MODELO_CRITICAS+"B;3250;1625;250\n")
        self.rodar()
        t = DIAGRAMA + "aco;0;3250;0;32.5;8581\naco;3250;6500;32.5;0;8581\n"
        self.campo("file_uploader", "Diagramas de serviço").upload("s.csv", t.encode(), "text/csv")
        self.rodar()
        self.mudar("text_input", "Origem dos diagramas", "Caso sintético")
        self.rodar()
        self.campo("button", "Confirmar diagramas").click()
        self.mudar("checkbox", "Confirmei todas as seções", True)
        self.rodar()
        # O CSV de serviço contém flexão na pré-cura sem o respectivo ELU informado.
        for t in ["Modelo e combinações","Origem do Ec informado","Conectores, costura e ligações","Laje e verificações",
                  "Conciliação da pré-cura"]:
            self.mudar("text_input", t, "Teste")
        self.rodar()
        self.mudar("checkbox", "O responsável conferiu", True)
        d = self.rodar()
        self.assertTrue(d["externos_confirmados"])
        self.assertTrue(d["cobertura_secoes_criticas_lote"])
        self.assertEqual(d["diagramas_ativos_els"]["estado"], "confirmado")
        self.assertEqual(self.importar(d), d)
        self.mudar("radio", UNIDADE, "kgf·m")
        k = self.rodar()
        self.assertEqual(k["referencias_fechamento"], d["referencias_fechamento"])
        self.assertEqual(k["diagramas_ativos_els"], d["diagramas_ativos_els"])
        invalido = dict(k, formulario={**k["formulario"],"msdkgf·m":None})
        self.assertEqual(self.importar(invalido), k)
