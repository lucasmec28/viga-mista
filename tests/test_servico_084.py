"""Controles de flecha e de fase da auditoria 0.8.3 (A04, R02, R03)."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from diagramas import MODELO
from interface_fases import conferir_pre_cura
from servico import FIXO, LIMITE_MM, PROPORCIONAL, conferir_inercias

APP = Path(__file__).resolve().parents[1] / "app.py"


class Consistencia(unittest.TestCase):
    def test_inercia_da_regiao_negativa_tem_referencia_propria(self):
        # Uma seção fissurada pode ter I muito diferente da mista positiva.
        ref = {"aco":3000., "curta":10984.6, "longa":8813.2}
        fases = {"curta":[(0,100,-80,0,4650.),(100,600,0,80,10985.)],
                 "longa":[(0,600,0,-80,4780.)]}
        linhas, avisos, erros = conferir_inercias(fases,ref,round)
        self.assertEqual(len(linhas),2)
        self.assertFalse(avisos or erros)
        fases["longa"] = [(0,600,0,-80,4780.e4)]
        self.assertTrue(conferir_inercias(fases,ref,round)[2])

    def test_flecha_total_sem_parcela_do_aco_no_csv(self):
        campos = {"obra/positivo/0/msd/kN·m":40., "flecha/parcela":"Total"}
        def motivos(diagramas):
            return conferir_pre_cura(False,campos,[27.,28.,11.],[],{},diagramas)
        self.assertFalse(motivos(None))  # fonte externa sem decomposição
        self.assertTrue(motivos({"flecha_mm":12.66}))
        self.assertTrue(motivos({"extremos_pre_cura_kNm":[0.,0.]}))
        self.assertFalse(motivos({"extremos_pre_cura_kNm":[0.,25.]}))
        campos["flecha/parcela"] = "Incremental"
        self.assertFalse(motivos({"flecha_mm":12.66}))


class ServicoNaTela(unittest.TestCase):
    def setUp(self):
        captura = patch("streamlit.download_button",return_value=False)
        self.baixar = captura.start()
        self.addCleanup(captura.stop)
        self.a = AppTest.from_file(str(APP),default_timeout=60).run()
        self.mudar(**{"Vão da viga":8000., "Perfil de aço":"W 250 × 17,9",
                      "Pino alinhado diretamente":True, "A envoltória tem":"Não",
                      "Especificação do aço":"Ensaio de software", "Confirmei que não há":True,
                      "Condição construtiva":"Escorada conforme L.1.1.2 g",
                      "Inserir momentos de serviço":True, "Conferir flecha (ELS)":True,
                      "#obra/positivo/0/msd":0., "#obra/negativo/0/msd":0., "#obra/vsd":0.,
                      "Momento positivo máximo":84., "Cortante máximo de cálculo":21.})
        self.mudar(**{"Pós-cura de longa":60., "#flecha_p_Pós-cura de longa":60.})

    def campo(self,nome):
        for tipo in ("number_input","radio","checkbox","selectbox","button","file_uploader","text_input"):
            for w in getattr(self.a,tipo):
                if ("/"+nome[1:] in str(w.key) if nome.startswith("#") else w.label.startswith(nome)):
                    return w
        self.fail("Campo ausente: "+nome)

    def mudar(self,**valores):
        for n,v in valores.items():
            self.campo(n).set_value(v)
        self.a.run()
        self.assertFalse(self.a.exception)

    def dados(self):
        return json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                               if c.args[0]=="Exportar caso em JSON"))

    def reabrir(self,dados):
        self.campo("Arquivo do Viga").upload("caso.json",json.dumps(dados).encode(),"application/json").run()
        self.campo("Importar caso").click().run()
        self.assertFalse(self.a.exception)
        self.assertFalse(any("caso anterior" in v.value for v in self.a.error))

    def test_a04_limites_distintos_e_json_ambos_os_sentidos(self):
        self.mudar(**{"Divisor do vão":500.})
        self.mudar(**{"Critério do limite":FIXO})
        self.mudar(**{LIMITE_MM:15.})
        self.assertEqual(self.dados()["situacao"],"REPROVADO")
        self.mudar(**{"Critério do limite":PROPORCIONAL})
        self.assertEqual(self.campo("Divisor do vão").value,500.)
        self.mudar(**{"Divisor do vão":350.})
        self.reabrir(self.dados())
        self.mudar(**{"Critério do limite":FIXO})
        self.assertEqual(self.campo(LIMITE_MM).value,15.)
        self.assertAlmostEqual(sum(self.dados()["flecha_por_momentos"]["parcelas_mm"]),18.15458,4)
        self.assertEqual(self.dados()["situacao"],"REPROVADO")
        self.mudar(**{"Critério do limite":PROPORCIONAL})
        self.mudar(**{"Divisor do vão":480.})
        self.mudar(**{"Critério do limite":FIXO})
        self.reabrir(self.dados())
        self.mudar(**{"Critério do limite":PROPORCIONAL})
        self.assertEqual(self.campo("Divisor do vão").value,480.)
        self.mudar(**{"Vão da viga":6500.})
        self.mudar(**{"Critério do limite":FIXO})
        self.assertEqual(self.campo(LIMITE_MM).value,15.)
        self.assertTrue(self.dados()["criterio_flecha"]["pendente"])

    def test_r02_conferir_inercia_por_fase_e_unidade(self):
        self.mudar(**{"Pós-cura de longa":80., "Momento positivo máximo":112.,
                      "Cortante máximo de cálculo":28.,
                      "Como verificar a flecha":"Calcular com diagramas por fase (CSV)"})
        for i in (10984.6,8813.2,88132000.):
            with self.subTest(i=i):
                csv = MODELO+f"longa;0;4000;0;80;{i}\nlonga;4000;8000;80;0;{i}\n"
                self.campo("Diagramas de serviço").upload("els.csv",csv.encode(),"text/csv").run()
                self.mudar(**{"Origem dos diagramas":"Ensaio numérico"})
                self.campo("Confirmar diagramas").click().run()
                self.assertFalse(self.a.exception)
                d = self.dados()
                res = d["resultado_diagramas_els"]
                if i==10984.6:
                    self.assertIn("curta duração",res["alertas_inercias"][0])
                    self.assertTrue(any("justificativa das inércias" in p for p in d["verificacoes_externas_pendentes"]))
                    self.assertAlmostEqual(res["flecha_mm"],19.4211,3)
                elif i==8813.2:
                    self.assertFalse(res["alertas_inercias"])
                    self.assertAlmostEqual(res["flecha_mm"],24.2061,3)
                    self.assertEqual(d["situacao"],"REPROVADO")
                else:
                    self.assertIsNone(res)
                    self.assertTrue(any("10.000" in e for e in d["pendente"]))
                    self.assertNotEqual(d["situacao"],"ATENDE")

    def test_r03_incremental_e_total(self):
        self.mudar(**{"Condição construtiva":"Esforços relevantes no aço antes da cura",
                      "#obra/positivo/0/msd":40.,"#obra/vsd":20.,
                      "Momento positivo máximo":98., "Cortante máximo":49.,
                      "Pós-cura de curta":28., "Pós-cura de longa":11., "Pré-cura no perfil":27.,
                      "#flecha_q_Pós-cura de longa":11., "#flecha_q_Pós-cura de curta":28.,
                      "#flecha_p_Pós-cura de longa":0.})
        d = self.dados()
        self.assertAlmostEqual(sum(d["flecha_por_momentos"]["parcelas_mm"]),12.66,2)
        self.assertTrue(any("flecha total" in e for e in d["alertas_pre_cura"]))
        self.assertTrue(any("conciliação" in e for e in d["verificacoes_externas_pendentes"]))
        self.mudar(**{"Parcela de flecha":"Incremental"})
        self.assertFalse(self.dados()["alertas_pre_cura"])
        self.reabrir(self.dados())
        self.assertEqual(self.campo("Parcela de flecha").value,"Incremental")
        self.mudar(**{"Parcela de flecha":"Total"})
        self.assertIsNone(self.dados()["flecha_por_momentos"])
        self.mudar(**{"#flecha_q_Pré":27.,"#flecha_q_Pós-cura de longa":11.,
                      "#flecha_q_Pós-cura de curta":28.})
        d = self.dados()
        self.assertFalse(d["alertas_pre_cura"])
        self.assertAlmostEqual(sum(d["flecha_por_momentos"]["parcelas_mm"]),51.94,2)
        self.assertEqual(d["situacao"],"REPROVADO")


if __name__ == "__main__":
    unittest.main()
