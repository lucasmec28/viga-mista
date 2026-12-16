"""Momento total e pós-cura na conferência da flecha pelo CSV."""
import json
from math import nextafter
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from diagramas import MODELO, integrar_diagramas, ler_diagramas
from formatacao import num
from servico import conferir_inercias


class SinaisDoServico(TestCase):
    def avaliar(self, fases, incremental=False):
        return conferir_inercias(fases, dict(aco=10000., curta=30000., longa=25000.), num,
            apoios_els={"esquerdo":13500., "direito":13500.}, incremental=incremental)

    def test_caso_com_duas_hipoteses_e_mudanca_da_conclusao_da_flecha(self):
        refs = dict(aco=21614.865067, curta=57255.950264, longa=40001.719249)
        for ix,esperado in ((29944.691213, 3.173496255),(57255.950264, 4.077474347)):
            with self.subTest(ix=ix):
                csv = MODELO + ("aco;0;4500;-180;30;21614.865067\naco;4500;6000;30;0;21614.865067\n"
                               f"curta;0;1500;0;60;{ix}\ncurta;1500;3000;60;40;{ix}\n"
                                "curta;3000;6000;40;0;57255.950264\n")
                fases = ler_diagramas(csv, 6000)
                linhas, avisos, erros = conferir_inercias(fases, refs, num,
                    apoios_els={"esquerdo":29944.69121252352})
                self.assertFalse(erros)
                self.assertIn("sinais opostos", avisos[0])
                self.assertEqual(linhas[1]["sinais_opostos"], [
                    dict(xi_mm=0,xf_mm=3000,sinal_total=-1,sinal_pos_cura=1)])
                r = integrar_diagramas(fases,6000)
                self.assertAlmostEqual(r["flecha_mm"], esperado, places=7)
                self.assertEqual(r["flecha_mm"] < 3.5, ix == 29944.691213)

    def test_zeros_internos_entre_extremos_com_sinais_coincidentes(self):
        # M total zera em 3000, M pós em 2500. Nos dois extremos
        # de cada trecho os sinais coincidem, mas não entre os zeros.
        fases = dict(aco=[(0, 5000, -2, -2, 10000)],
                     curta=[(0, 5000, -10, 10, 13500)])
        linhas, avisos, erros = self.avaliar(fases)
        self.assertFalse(erros)
        self.assertTrue(any("sinais opostos" in a for a in avisos))
        self.assertEqual(linhas[1]["sinais_opostos"], [
            dict(xi_mm=2500,xf_mm=3000,sinal_total=-1,sinal_pos_cura=1)])
        self.assertEqual(linhas[1]["regioes_negativas"][0]["xf_mm"], 3000)
        # A faixa ambígua não libera erro de I− onde ambos são negativos.
        fases["curta"] = [(0, 5000, -10, 10, 30000)]
        self.assertIn("Confira I−", self.avaliar(fases)[2][0])

    def test_soma_pos_cura_em_malhas_distintas_e_salto(self):
        # Um incremento negativo isolado não basta para detectar inversão.
        fases = dict(aco=[(0, 6000, 18, 18, 10000)],
                     curta=[(0, 3000, -10, -10, 30000),(3000, 6000, 5, 5, 30000)],
                     longa=[(0, 2000, 20, 20, 25000),(2000, 6000, 2, 2, 25000)])
        linhas, avisos, erros = self.avaliar(fases)
        self.assertFalse(erros)
        self.assertEqual(len(avisos), 2)
        for linha in linhas[1:]:
            self.assertEqual(linha["sinais_opostos"], [
                dict(xi_mm=2000, xf_mm=3000, sinal_total=1, sinal_pos_cura=-1)])
        linhas, avisos, erros = self.avaliar(fases, incremental=True)
        self.assertFalse(any(l["sinais_opostos"] for l in linhas))
        self.assertTrue(any("estado inicial" in s for s in avisos))
        fases["longa"] = [(0,6000,20,20,25000)]
        _, avisos, erros = self.avaliar(fases)
        self.assertFalse(avisos or erros)

    def test_cancelamento_e_faixas_curtas(self):
        fases = dict(aco=[(0, 5000, -1e-9, -1e-9, 10000)],
                     curta=[(0, 5000, -10, 10, 13500)])
        linhas, avisos, erros = self.avaliar(fases)
        faixa = linhas[1]["sinais_opostos"][0]
        self.assertAlmostEqual(faixa["xf_mm"]-faixa["xi_mm"], 2.5e-7, places=11)
        self.assertFalse(erros)
        self.assertTrue(any("sinais opostos" in m for m in avisos))
        # Cancelamento no limite de precisão, sem falsa faixa de sinal definido.
        fases["curta"] = [(0,5000,10,10,30000)]
        fases["aco"] = [(0,5000,-15,-15,10000)]
        fases["longa"] = [(0,5000,nextafter(-10.,0.),-10.,25000)]
        linhas, avisos, erros = self.avaliar(fases)
        self.assertFalse(erros)
        self.assertFalse(any(l["sinais_opostos"] for l in linhas))
        self.assertIn("anulam", avisos[0])

    def test_unidades_e_zeros(self):
        fases = dict(aco=[(0,5000,15,15,10000)], curta=[(0,5000,-10,-10,3e8)])
        self.assertIn("1.000 vezes", self.avaliar(fases)[2][0])
        fases = dict(aco=[(0,5000,0,0,10000)], curta=[(0,5000,0,0,30000)])
        for incremental in (True, False):
            linhas, avisos, erros = self.avaliar(fases, incremental)
            self.assertFalse(erros)
            self.assertIn("momentos do CSV são nulos", avisos[0])
            self.assertTrue(all(l["csv_zerado"] and l["alerta"] for l in linhas))
        fases["aco"] = [(0,5000,15,15,10000)]
        _, avisos, erros = self.avaliar(fases)
        self.assertFalse(avisos or erros)


class JustificativaNaTela(TestCase):
    def test_fechamento_distingue_inversao_e_diagrama_nulo(self):
        botoes = self.enterContext(patch("streamlit.download_button", return_value=False))
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=60)
        def rodar():
            botoes.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            return json.loads(next(x.args[1] for x in botoes.call_args_list if x.args[0] == "Exportar caso em JSON"))
        def campo(tipo, texto):
            return next(w for w in getattr(app,tipo) if w.label.startswith(texto))
        rodar()
        campo("checkbox","Conferir flecha (ELS)").check()
        rodar()
        campo("radio","Como verificar a flecha").set_value("Calcular com diagramas por fase (CSV)")
        rodar()
        for nome,csv,chave,motivo in (
            ("fases", "aco;0;6500;25;25;8000\ncurta;0;6500;-5;-5;26000\n", "sinais_csv", "sinais opostos"),
            ("vazio", "curta;0;6500;0;0;26000\n", "nulos_csv", "momentos nulos")):
            campo("file_uploader","Diagramas de serviço").upload(nome+".csv", (MODELO+csv).encode(), "text/csv")
            rodar()
            campo("text_input","Origem dos diagramas").set_value("Modelo de teste")
            rodar()
            campo("button","Confirmar diagramas").click()
            d = rodar()
            self.assertTrue(d["resultado_diagramas_els"]["alertas_inercias"])
            self.assertTrue(any(motivo in s for s in d["verificacoes_externas_pendentes"]))
            self.assertNotEqual(d["situacao"], "ATENDE")
            self.assertNotIn("sinais_csv", d["referencias_fechamento"]["referencias"])
            campo_justificativa = next(w for w in app.text_input if w.key.endswith("/"+chave))
            self.assertEqual(campo_justificativa.value, "")
            campo_justificativa.set_value("Relatório sintético, item 2")
            d = rodar()
            self.assertEqual(d["referencias_fechamento"]["referencias"][chave], "Relatório sintético, item 2")
            self.assertFalse(any(motivo in s for s in d["verificacoes_externas_pendentes"]))
