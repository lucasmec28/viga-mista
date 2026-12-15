"""F04 e F05. Envoltória de d-d e domínio do modelo de malha uniforme."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import Caso, envoltoria_costura, verifica
from catalogos import perfil_catalogo
from equacoes import avaliar, desenvolvimento
from interacao import MODELO, verificar_lote
from memoria import conteudo, pdf, word


NOME = "W 200 × 26,6"
APP = Path(__file__).resolve().parents[1] / "app.py"


def caso():
    return Caso(perfil_catalogo(NOME), 8000, 345, 30, 27000, 50, 110, 812.5, 812.5, 134,
                False, 19, 450, 95, 105, 10, 2, 57.5, 305, 100, 80, False, 305, 120, 90,
                4000, True, largura_por_vao=True, exige_completa=True)


class Costura(TestCase):
    def test_F04_invariancia_por_troca_do_principal_e_equacoes_do_governante(self):
        for principal, adicional in [(caso(), ("B", 0, 3000, 8000, 100)),
                                      (replace(caso(), x_max=3000, msd=100), ("A", 0, 4000, 8000, 120))]:
            r = verifica(principal)
            lote = verificar_lote(principal, [adicional])
            checks, arm = envoltoria_costura(principal, r, 200, 600, 2400, lote)
            gov = arm["governante"]
            self.assertEqual((gov["pico_mm"], gov["lado"]), (3000, "esquerdo"))
            self.assertEqual(len(arm["trechos"]), 4)
            self.assertAlmostEqual(checks[0][1], 3420*345/1100/3)
            self.assertAlmostEqual(checks[0][2], 312.9685, places=4)
            self.assertGreater(checks[0][1], checks[0][2])
            self.assertGreater(arm["At_necessaria_mm2_m"], 200)
            calculos = desenvolvimento(principal, r, r["checks"]+checks, {"costura":arm})
            valores = {v.nome:v.resultado for k,v in calculos if k=="eq"}
            self.assertAlmostEqual(valores["L_m"], 3000)
            self.assertAlmostEqual(valores["A_req"], arm["At_necessaria_mm2_m"])
            for k, v in calculos:
                if k == "criterio" and v[0].startswith("Costura"):
                    _, _, a, b, variaveis, sd, rd, _ = v
                    self.assertAlmostEqual(avaliar(a, variaveis), sd)
                    self.assertAlmostEqual(avaliar(b, variaveis), rd)

    def test_F04_larguras_e_forcas_por_regiao_de_viga_continua(self):
        c = replace(caso(), largura_por_vao=False, largura_dir=380)
        r = verifica(c)
        lot = verificar_lote(c, [("B", 1100, 2700, 4300, 60)])
        _, arm = envoltoria_costura(c, r, 200, 600, 2400, lot)
        for t in arm["trechos"][2:]:
            # A largura por lado se limita a 3200/8. Não usar a largura do caso principal.
            self.assertEqual((t["b_esq_mm"], t["b_dir_mm"]), (400, 380))
            fhd = min(3420*345/1100, 0.85*30*780*60/1400)
            self.assertAlmostEqual(t["fhd_kN"], fhd)
            forca = min(t["n"]*arm["q_demanda_kN"], fhd)
            self.assertAlmostEqual(t["vSd_kN_m"], 2*400/780*forca/1.6)

    def test_F04_demanda_usa_limite_superior_e_sinaliza_esmagamento(self):
        c = replace(caso(), pinos_linha=1, emh=40)
        r = verifica(c)
        r["q_max"] = 1.25*r["q"]
        _, arm = envoltoria_costura(c, r, 200, 600, 2400)
        self.assertAlmostEqual(arm["trechos"][0]["forca_kN"], r["ne"]*r["q_max"])
        lote = verificar_lote(c, [("Menor", 0, 110, 8000, 70)])
        _, arm = envoltoria_costura(c, r, 200, 600, 2400, lote)
        self.assertGreater(arm["governante"]["vSd_kN_m"], arm["vRd_limite_kN_m"])
        self.assertIsNone(arm["At_necessaria_mm2_m"])

    def test_F05_recuos_e_estacao_unica(self):
        c = replace(caso(), vao=10000, x_max=5000, primeira=2200, msd=180, vsd=72)
        auto = verifica(c)
        self.assertEqual(len(auto["posicoes"]), 26)
        manual = verifica(replace(c, estacoes_reais=tuple(auto["posicoes"])))
        self.assertEqual(auto["malha"], manual["malha"])
        self.assertFalse(auto["malha_uniforme"])
        self.assertEqual(auto["malha"]["recuo_esq_mm"], 2200)
        self.assertEqual(auto["malha"]["recuo_dir_mm"], 175)
        self.assertEqual(auto["passo_fix_forma"], 305)
        for result in (auto, manual):
            with self.assertRaisesRegex(ValueError, "malha uniforme"):
                envoltoria_costura(c, result, 150, 600, 2400)
        self.assertTrue(verifica(replace(c, primeira=305))["malha_uniforme"])
        unico = verifica(replace(c, primeira=9900))
        self.assertFalse(unico["malha_uniforme"])
        self.assertIsNone(unico["passo_fix_forma"])
        self.assertFalse(any(k[0].startswith("Espaçamento longitudinal") for k in unico["checks"]))


class InterfaceCostura(TestCase):
    def test_F04_F05_tela_arquivos_e_verificacao_externa(self):
        with patch("streamlit.download_button", return_value=False) as download, \
             patch("memoria.conteudo", wraps=conteudo) as mc:
            a = AppTest.from_file(str(APP),default_timeout=40).run()

            def campo(prefixo,tipo="number_input"):
                return next(w for w in getattr(a,tipo) if w.label.startswith(prefixo))

            def dados():
                self.assertFalse(a.exception)
                return json.loads(next(x.args[1] for x in reversed(download.call_args_list)
                                       if x.args[0]=="Exportar caso em JSON"))

            campo("Perfil de aço", "selectbox").select(NOME)
            campo("Vão da viga").set_value(8000.)
            campo("Pinos por estação", "selectbox").select(2)
            campo("Verificar a armadura de costura", "checkbox").check().run()
            campo("Área superior transversal").set_value(200.)
            campo("Regiões positivas ELU","text_area").set_value(MODELO+"B;0;3000;8000;100").run()
            self.assertEqual(dados()["costura"]["governante"]["combinacao"], "B")
            self.assertTrue(any("Costura" in x.value for x in a.error))
            for nivel in ("Simplificada","Detalhada","Completa"):
                blocos = conteudo(*mc.call_args.args[:-1], nivel)
                doc = Document(BytesIO(word(blocos)))
                self.assertTrue(doc.paragraphs[2].text.startswith("REPROVADO"))
                self.assertTrue(any("em B, lado esquerdo" in p.text and "357,55" in p.text
                                    for p in doc.paragraphs))
                if nivel!="Completa":
                    self.assertTrue(pdf(blocos).startswith(b"%PDF"))
            campo("Regiões positivas ELU","text_area").set_value("")
            campo("Vão da viga").set_value(10000.)
            campo("Primeira estação").set_value(2200.)
            campo("Área superior transversal").set_value(150.)
            campo("Momento positivo máximo").set_value(180.)
            campo("Cortante máximo").set_value(72.).run()
            auto = dados()
            self.assertTrue(auto["costura_externa"])
            self.assertIsNone(auto["costura"])
            self.assertTrue(any("Recuo extremo" in x.value for x in a.warning))
            self.assertTrue(any("transferência local" in x for x in auto["verificacoes_externas_pendentes"]))
            self.assertFalse(any(l["Verificação"].startswith("Costura") for l in auto["verificações"]))
            campo("Posições das estações","text_area").set_value(";".join(map(str,auto["estações_mm"]))).run()
            self.assertEqual(dados()["malha_conectores"], auto["malha_conectores"])
            self.assertTrue(dados()["costura_externa"])
            campo("Verificar a armadura de costura", "checkbox").uncheck().run()
            self.assertTrue(any("transferência local" in x for x in dados()["verificacoes_externas_pendentes"]))
