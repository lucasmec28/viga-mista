"""Flechas por M/EI. A referência depende da região e do sinal acumulado."""
from unittest import TestCase

from calculo import Caso, Perfil, verifica
from diagramas import MODELO, ler_diagramas, integrar_diagramas
from formatacao import num
from servico import conferir_inercias, referencias_apoios
from test_memorias_082 import blocos, texto_memoria


class RigidezNegativa(TestCase):
    def setUp(self):
        perfil = Perfil.soldado(150., 100., 100., 7., 7., 5.)
        self.c = Caso(perfil, 4000, 250, 30, 28000, 50, 140, 1700, 1700, 125, True,
                      19, 420, 110, 120, 10, 1, 0, 100, 50, 0, True, None, 60, 65, 3000, False)
        self.r = verifica(self.c)
        self.refs = dict(aco=perfil.inercia/1e4, curta=self.r["curta"].ief/1e4,
                         longa=self.r["longa"].ief/1e4)
        self.arm = dict(mista=dict(area=400., cobr_eixo=25.))
        self.apoios = referencias_apoios(self.c, dict(esquerdo=self.arm, direito=self.arm))
        self.ix = self.apoios["esquerdo"]

    def avaliar(self, fases, apoios=None, incremental=False):
        return conferir_inercias(fases, self.refs, num,
            apoios_els=self.apoios if apoios is None else apoios, incremental=incremental)

    def test_erro_abaixo_da_positiva_e_troca_de_unidade(self):
        self.assertAlmostEqual(self.ix, 2082.575733, 6)
        for fator in (1., 1.001, 2., 10., 1e4):
            with self.subTest(fator=fator):
                texto = MODELO + f"curta;0;4000;-25;-25;{fator*self.ix:.6f}\n"
                fases = ler_diagramas(texto, 4000)
                linhas, avisos, erros = self.avaliar(fases)
                resultado = integrar_diagramas(fases, 4000)
                self.assertAlmostEqual(resultado["flecha_mm"] * fator, 12.004365, 6)
                if fator != 1:
                    self.assertIn("2082,575733", erros[0])
                    continue
                self.assertGreater(resultado["flecha_mm"], 4000/350)
                self.assertFalse(erros or avisos)
                zona = linhas[0]["regioes_negativas"][0]
                self.assertEqual(zona["apoio"], "esquerdo e direito")
                self.assertEqual(zona["referencia_cm4"], self.ix)
                resultado.update(conferencia_inercias=linhas)
                meta = dict(resultado_diagramas_els=resultado, diagramas_ativos_els={"referencia":"CSV de prova"})
                for modo in ("Simplificada", "Detalhada", "Completa"):
                    saida = texto_memoria(blocos(self.c, self.r, self.r["checks"], meta, modo))
                    self.assertIn("I− = 2.082,575733 cm⁴", saida)

    def test_soma_com_malhas_diferentes_e_zeros_proprios(self):
        aco = self.refs["aco"]
        curta = self.refs["curta"]
        apoios = referencias_apoios(self.c, dict(esquerdo=self.arm, direito={"aco":{"mrd":100}}))
        fases = dict(aco=[(0, 2000, -25, 15, aco), (2000, 4000, 15, -25, aco)],
                     curta=[(0, 1000, 5, 5, self.ix), (1000, 3000, 5, 5, curta), (3000, 4000, 5, 5, aco)])
        linhas, avisos, erros = self.avaliar(fases, apoios)
        self.assertFalse(erros)
        self.assertIn("sinais opostos", avisos[0])
        e, d = linhas[1]["regioes_negativas"]
        self.assertEqual((e["xf_mm"], d["xi_mm"]), (1000, 3000))
        self.assertEqual((e["referencia_cm4"], d["referencia_cm4"]), (self.ix, aco))
        fases["curta"] = [(0, 4000, 5, 5, curta)]
        _, avisos, erros = self.avaliar(fases, apoios)
        self.assertFalse(erros)
        self.assertIn("sinais opostos", avisos[0])

    def test_descarga_sem_flexao_negativa(self):
        fases = dict(aco=[(0, 4000, 50, 50, self.refs["aco"])],
                     curta=[(0, 4000, -20, -25, self.refs["curta"])])
        linhas, avisos, erros = self.avaliar(fases)
        self.assertFalse(erros)
        self.assertIn("sinais opostos", avisos[0])
        self.assertFalse(linhas[1]["regioes_negativas"])
        self.assertTrue(linhas[1]["trechos_negativos"])
        self.assertTrue(self.avaliar(fases, incremental=True)[1])

    def test_sinal_interno_e_dados_ausentes(self):
        fases = dict(longa=[(0, 2000, 5, -5, self.ix), (2000, 4000, -5, 5, self.ix)])
        linhas, avisos, erros = self.avaliar(fases)
        self.assertFalse(erros)
        self.assertIn("região interna", avisos[0])
        self.assertIsNone(linhas[0]["regioes_negativas"][0]["referencia_cm4"])
        incompletos = dict(esquerdo={"mista":{"cobr_eixo":25}}, direito={"mista":{"area":100, "cobr_eixo":95}})
        self.assertEqual(referencias_apoios(self.c, incompletos), {})
        fases["longa"] = [(0, 4000, -5, -5, self.ix)]
        self.assertIn("Sem referência", self.avaliar(fases, {})[1][0])

    def test_referencias_distintas_e_cancelamento_exigem_conferencia(self):
        apoios = dict(esquerdo=self.ix, direito=1.1*self.ix)
        fases = dict(curta=[(0, 4000, -10, -10, 2*self.ix)])
        self.assertTrue(self.avaliar(fases, apoios)[2])
        fases["curta"] = [(0, 1800, -10, -10, self.ix), (1800, 4000, -10, -10, 1.1*self.ix)]
        _, avisos, erros = self.avaliar(fases, apoios)
        self.assertTrue(avisos)
        self.assertFalse(erros)
        fases["longa"] = [(0, 4000, 10, 10, self.refs["longa"])]
        _, avisos, erros = self.avaliar(fases, apoios)
        self.assertIn("anulam", avisos[0])
        self.assertFalse(erros)

    def test_salto_sem_interpolacao_entre_lados(self):
        fases = dict(curta=[(0, 2000, 20, 20, self.refs["curta"]), (2000, 4000, -5, -5, self.ix)])
        linhas, avisos, erros = self.avaliar(fases)
        self.assertFalse(avisos or erros)
        zona = linhas[0]["regioes_negativas"][0]
        self.assertEqual((zona["xi_mm"], zona["apoio"]), (2000, "direito"))


class FlechaNaTela(TestCase):
    def test_duas_armaduras_csv_invalidacao_e_json(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        from interface_fases import FIXA, MISTA
        saida = self.enterContext(patch("streamlit.download_button", return_value=False))
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=60)

        def rodar():
            saida.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            return json.loads(next(x.args[1] for x in saida.call_args_list if x.args[0] == "Exportar caso em JSON"))

        rodar()
        app.selectbox(key="vm/0/Vínculos da viga na fase final").select(FIXA)
        app.number_input(key="vm/0/Vão da viga entre eixos de apoio (mm)").set_value(6000.)
        rodar()
        for n,v in {"positivo/kN·m":120., "vsd":240., "zero_e":1267.949, "zero_d":4732.051,
                    "xmax":3000., "esquerdo/msd/kN·m":240., "direito/msd/kN·m":240.}.items():
            app.number_input(key="vm/0/final/"+n).set_value(v)
        next(x for x in app.checkbox if x.label.startswith("Conferir flecha (ELS)")).set_value(True)
        rodar()
        for lado in ("esquerdo", "direito"):
            app.selectbox(key="vm/0/final/"+lado+"/sec").select(MISTA)
        next(x for x in app.radio if x.label.startswith("Como verificar a flecha")).set_value(
            "Calcular com diagramas por fase (CSV)")
        rodar()
        for lado in ("esquerdo", "direito"):
            for k,v in {"as":400., "c":25., "mcr_dist/kN·m":1000.}.items():
                app.number_input(key="vm/0/final/"+lado+"/"+k).set_value(v)
        dados = rodar()
        ix = next(x["ineg"] for x in dados["resistências_por_trecho"] if x.get("ineg"))/1e4
        for f in (1.1, 1.):
            texto = MODELO+f"curta;0;6000;-25;-25;{f*ix:.6f}\n"
            next(x for x in app.file_uploader if x.label == "Diagramas de serviço").upload(
                "prova.csv", texto.encode(), "text/csv")
            rodar()
            next(x for x in app.text_input if x.label.startswith("Origem dos diagramas")).set_value("Modelo A")
            rodar()
            next(x for x in app.button if x.label.startswith("Confirmar diagramas")).click()
            dados = rodar()
            if f > 1.:
                self.assertIsNone(dados["resultado_diagramas_els"])
                self.assertTrue(any("Confira I−" in s for s in dados["pendente"]))
            else:
                self.assertAlmostEqual(dados["resultado_diagramas_els"]["flecha_mm"], 5.202701, 6)
        next(x for x in app.file_uploader if x.label.startswith("Arquivo do Viga")).upload(
            "caso.json", json.dumps(dados).encode(), "application/json")
        rodar()
        next(x for x in app.button if x.label.startswith("Importar caso")).click()
        restaurado = rodar()
        self.assertEqual(restaurado["resultado_diagramas_els"], dados["resultado_diagramas_els"])
        for x in app.number_input:
            if x.label.startswith("Área de armadura efetiva"):
                x.set_value(350.)
        alterado = rodar()
        self.assertIsNone(alterado["resultado_diagramas_els"])
        self.assertEqual(alterado["diagramas_ativos_els"]["estado"], "pendente")
