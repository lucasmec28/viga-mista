"""Regressões A04/A05 com combinações e cargas de referência independentes."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from interface_fases import conferir_pre_cura
from servico import compor_incrementos, conferir_inercias


class Fases(unittest.TestCase):
    def test_dois_zeros_e_omissao_inversa(self):
        campos = {"obra/positivo/0/msd/kN·m":63, "obra/vsd":35}
        flecha = [(0,0), (0,50), (35,0)]
        m = [0,50,35]
        motivos = conferir_pre_cura(False,campos,m,flecha,{},None,cp_obra_kn_m=5)
        self.assertIn("5 kN/m", motivos[0])
        self.assertIn("tensões de serviço e flecha total", motivos[0])
        self.assertTrue(conferir_pre_cura(False,{},m,flecha,{},None,cp_obra_kn_m=5))
        self.assertTrue(conferir_pre_cura(False,campos,m,[],{},{"flecha_mm":10}))
        self.assertTrue(conferir_pre_cura(False,campos,m,[],{},None))
        self.assertFalse(conferir_pre_cura(True,{},m,flecha,{},None,cp_obra_kn_m=5))
        flecha[0] = (40,0)
        motivos = conferir_pre_cura(False,campos,m,flecha,{},None)
        self.assertIn("tensões de serviço", motivos[0])
        m[0] = 40
        self.assertFalse(conferir_pre_cura(False,campos,m,flecha,{},None))
        campos["flecha/parcela"] = "Incremental"
        flecha[0] = (0,0)
        self.assertFalse(conferir_pre_cura(False,campos,m,flecha,{},None))

    def test_trecho_negativo_ou_mudanca_de_sinal(self):
        ref = {"aco":8581., "curta":28424.41, "longa":21000.}
        fases = {"curta":[(0,8000,-75,-75,28424.4)]}
        linhas,avisos,erros = conferir_inercias(fases,ref,round)
        self.assertFalse(erros)
        self.assertIn("negativo", avisos[0])
        self.assertTrue(linhas[0]["trechos_negativos"][0]["proxima_positiva"])
        fases["curta"] = [(0,8000,-75,-75,11668.77)]
        linhas,avisos,erros = conferir_inercias(fases,ref,round)
        self.assertFalse(erros or avisos)
        self.assertEqual(linhas[0]["trechos_negativos"][0]["xf_mm"],8000)
        fases["curta"] = [(0,8000,-75,20,28424.41)]
        linhas,avisos,erros = conferir_inercias(fases,ref,round)
        self.assertTrue(linhas[0]["trechos_negativos"][0]["muda_sinal"])
        self.assertTrue(avisos)

    def test_sinais_e_ambas_as_cargas(self):
        m = [(1,2),(3,4),(5,6)]
        self.assertEqual(compor_incrementos(m,(8,9)),[(1,2),(-5,-5),(13,15)])
        self.assertEqual(m,[(1,2),(3,4),(5,6)])


class ELSNaTela(unittest.TestCase):
    def setUp(self):
        captura = patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False)
        self.baixar = captura.start()
        self.addCleanup(captura.stop)
        botao = patch("streamlit.download_button",self.baixar)
        botao.start()
        self.addCleanup(botao.stop)
        app = Path(__file__).resolve().parents[1]/"app.py"
        self.a = AppTest.from_file(str(app),default_timeout=60).run()
        self.rodar(("Vão da viga",8000.),("Eixo a eixo até a viga • esquerdo",2000.),
                   ("Eixo a eixo até a viga • direito",2000.),("Primeira estação",187.5),
                   ("Pinos por estação",2),("Momento positivo máximo",175.),("Cortante máximo",70.),
                   ("Construção • momento positivo",63.),("Construção • momento negativo",0.),
                   ("Construção • máximo",35.),("Inserir momentos de serviço",True),
                   ("Conferir flecha (ELS)",True),("Inserir cargas por área",True))
        self.rodar(("Construção • Permanente",2.5),("Pós-cura de curta",50.),("Pós-cura de longa",35.),
                   ("M de carga concentrada no centro · Pós-cura de curta",50.),
                   ("M de carga uniforme em todo o vão · Pós-cura de longa",35.))

    def campo(self,prefixo):
        return next(w for tipo in ("radio","selectbox","checkbox","number_input","text_input")
                    for w in self.a.get(tipo) if w.label.startswith(prefixo))

    def rodar(self,*pares):
        self.assertFalse(self.a.exception)
        for k,v in pares:
            self.campo(k).set_value(v)
        self.a.run()
        self.assertFalse(self.a.exception)
        return self.exportar()

    def exportar(self,nome="Exportar caso em JSON"):
        arq = next(c.args[1] for c in reversed(self.baixar.call_args_list) if c.args[0]==nome)
        return arq() if callable(arq) else json.loads(arq)

    def test_omissao_e_correcao(self):
        d = self.exportar()
        self.assertNotEqual(d["situacao"],"ATENDE")
        self.assertIn("5 kN/m",d["alertas_pre_cura"][0])
        self.assertTrue(any("conciliação" in p for p in d["verificacoes_externas_pendentes"]))
        self.assertAlmostEqual(sum(d["flecha_por_momentos"]["parcelas_mm"]),9.499,delta=.001)
        d = self.rodar(("Conferi no modelo por que a parcela",True))
        self.assertIn("pre_cura",d["excecoes_conferidas"])
        d = self.rodar(("Construção • Permanente",2.75))
        self.assertNotIn("pre_cura",d["excecoes_conferidas"])
        self.assertTrue(any("Pré-cura" in p for p in d["pendente"]))
        self.rodar(("Construção • Permanente",2.5))
        d = self.rodar(("Pré-cura no perfil",40.),("M de carga uniforme em todo o vão · Pré",40.))
        self.assertFalse(d["alertas_pre_cura"])
        self.assertAlmostEqual(sum(d["flecha_por_momentos"]["parcelas_mm"]),25.037,delta=.001)
        self.assertEqual(d["situacao"],"REPROVADO")

    def test_csv_com_inercia_positiva_em_incremento_negativo(self):
        from diagramas import MODELO
        self.rodar(("Como verificar a flecha","Calcular com diagramas por fase (CSV)"))
        csv = MODELO + "curta;0;8000;-75;-75;30070.24\n"
        next(w for w in self.a.file_uploader if w.label=="Diagramas de serviço").upload(
            "diagrama.csv",csv.encode(),"text/csv").run()
        self.rodar(("Origem dos diagramas","Ensaio A05"))
        next(w for w in self.a.button if w.label.startswith("Confirmar diagramas")).click().run()
        self.assertFalse(self.a.exception)
        d = self.exportar()
        diag = d["resultado_diagramas_els"]
        self.assertIn("negativo",diag["alertas_inercias"][0])
        self.assertTrue(any("justificativa das inércias" in p for p in d["verificacoes_externas_pendentes"]))
        self.assertAlmostEqual(diag["flecha_mm"],75.e6*8000**2/(8*200000*30070.24e4))
        doc = Document(BytesIO(self.exportar("Baixar memória em Word")))
        self.assertTrue(any("incremento negativo" in cell.text for t in doc.tables for r in t.rows for cell in r.cells))

    def test_efeito_lento_incluido_uma_vez(self):
        novo = self.rodar(("Parcela de flecha","Incremental"))
        self.assertIsNone(novo["flecha_por_momentos"])
        self.assertEqual(self.campo("M de carga concentrada no centro · Pós-cura de curta").value, 0.)
        self.assertEqual(self.campo("M de carga uniforme em todo o vão · Pós-cura de longa").value, 0.)
        d = self.rodar(("Divisor do vão",8000/15),
                       ("M de carga concentrada no centro · Pós-cura de curta",155.),
                       ("M de carga uniforme em todo o vão · Pós-cura de longa",0.))
        self.assertIsNone(d["flecha_por_momentos"])
        self.assertTrue(any("efeito lento" in msg for msg in d["pendente"]))
        d = self.rodar(("Efeito lento após","Sem efeito lento adicional a incluir"))
        self.assertAlmostEqual(sum(d["flecha_por_momentos"]["parcelas_mm"]),13.745595,places=5)
        self.rodar(("Efeito lento após","Incluir o efeito lento integral de cargas anteriores na seção mista"))
        d = self.rodar(("M de carga uniforme anterior",80.),("Memória de cálculo","Completa"))
        f = d["flecha_por_momentos"]
        self.assertAlmostEqual(f["efeito_residual_mm"],2.708227,places=5)
        self.assertAlmostEqual(sum(f["parcelas_mm"]),16.453822,places=5)
        self.assertEqual(d["situacao"],"REPROVADO")
        doc = Document(BytesIO(self.exportar("Baixar memória em Word")))
        self.assertTrue(any("2,708 mm" in cell.text for t in doc.tables for r in t.rows for cell in r.cells))
        self.assertTrue(any("flecha imediata" in par.text for par in doc.paragraphs))
        self.a.file_uploader[0].upload("ensaio.json",json.dumps(d).encode(),"application/json").run()
        self.a.button[0].click().run()
        self.assertFalse(self.a.exception)
        self.assertFalse(any("caso anterior" in msg.value for msg in self.a.error))
        self.assertEqual(self.exportar()["flecha_por_momentos"],f)
        d = self.rodar(("Parcela de flecha","Total"))
        self.assertIsNone(d["flecha_por_momentos"])
        self.assertTrue(any("momentos para a flecha" in m for m in d["pendente"]))
        d = self.rodar(("M de carga concentrada no centro · Pós-cura de curta",50.),
                       ("M de carga uniforme em todo o vão · Pós-cura de longa",35.))
        self.assertNotIn("efeito_residual_mm",d["flecha_por_momentos"])
        self.assertAlmostEqual(sum(d["flecha_por_momentos"]["parcelas_mm"]),9.499,delta=.001)


if __name__ == "__main__":
    unittest.main()
