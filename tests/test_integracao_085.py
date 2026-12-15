"""A02, A06 e A11. Tela, reabertura e documentos no mesmo caso."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from docx import Document


class CasosIntegrados(unittest.TestCase):
    def setUp(self):
        for alvo in ("streamlit.delta_generator.DeltaGenerator.download_button","streamlit.download_button"):
            p = patch(alvo, return_value=False)
            mock = p.start()
            self.addCleanup(p.stop)
            if alvo.startswith("streamlit.delta"):
                self.docs = mock
            else:
                self.json = mock
        self.t = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40)
        self.run_ui()

    def campo(self,prefixo):
        return next(x for tp in ("number_input","text_input","checkbox","selectbox","radio","button")
                    for x in self.t.get(tp) if x.label.startswith(prefixo))

    def run_ui(self,*pares):
        for label,val in pares:
            self.campo(label).set_value(val)
        self.docs.reset_mock()
        self.json.reset_mock()
        self.t.run()
        self.assertFalse(self.t.exception)
        return json.loads(next(a.args[1] for a in self.json.call_args_list if a.args[0]=="Exportar caso em JSON"))

    def reabrir(self,d):
        self.t.file_uploader[0].set_value(("teste.json",json.dumps(d).encode(),"application/json"))
        self.run_ui()
        self.campo("Importar caso").click()
        d=self.run_ui()
        self.assertFalse(any("caso anterior foi preservado" in x.value for x in self.t.error))
        return d

    def texto(self):
        doc=Document(BytesIO(next(a.args[1]() for a in self.docs.call_args_list if "Word" in a.args[0])))
        return " ".join([p.text for p in doc.paragraphs]+[cel.text for tab in doc.tables for row in tab.rows for cel in row.cells])

    def test_erro_de_uma_secao_nao_limpa_as_demais(self):
        self.run_ui(("Momento positivo máximo",350.),("Cortante máximo de cálculo",650.),
                    ("Há cargas concentradas",True))
        self.run_ui(("Número de seções críticas",2))
        d=self.run_ui(("Seção 1 • momento",360.),("Seção 2 • x",4750.),("Memória de cálculo","Completa"))
        self.assertEqual(d['situacao'],"REPROVADO")
        self.assertIn('supera o pico',' '.join(d['pendente']))
        self.assertEqual(d['seções_críticas'],[[4750.,80.]])
        self.assertIn("Cortante vertical",[v["Verificação"] for v in d['verificações'] if v["Resultado"]=="Não atende"])
        self.assertIn("supera o pico",self.texto())
        self.assertEqual(self.reabrir(d),d)
        self.assertNotIn('supera o pico',' '.join(self.run_ui(("Seção 1 • momento",200.))["pendente"]))

    def test_equilibrio_e_excecao_com_referencia(self):
        self.run_ui(("Nervuras em relação","Paralelas"),("Momento máximo no meio do vão",False),
                    ("Pino alinhado diretamente",True),("Eixo a eixo até a viga • esquerdo",400.),
                    ("Eixo a eixo até a viga • direito",400.),("Primeira estação",40.))
        d=self.run_ui(("Distância do apoio esquerdo a M máximo",500.),("Momento positivo máximo",180.),
                      ("Cortante máximo de cálculo",30.),("Espaçamento longitudinal",80.))
        self.assertAlmostEqual(d['equilibrio_elu']['v_min_kN'],360.)
        self.assertTrue(any(x.startswith("Equilíbrio") for x in d["pendente"]))
        self.assertIn("360,000 kN",self.texto())
        d=self.run_ui(("Há momento externo aplicado",True))
        self.assertTrue(any('equilíbrio com momento' in s for s in d["verificacoes_externas_pendentes"]))
        self.assertIn("binario",d['excecoes_conferidas'])
        self.assertEqual(self.reabrir(d),d)
        d=self.run_ui(("Cortante máximo de cálculo",31.))
        self.assertFalse(d['excecoes_conferidas'])
        self.assertTrue(any(x.startswith("Equilíbrio") for x in d["pendente"]))
        d=self.run_ui(("Cortante máximo de cálculo",360.))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertFalse(d["equilibrio_elu"]["exige_justificativa"])
        self.assertFalse(d['excecoes_conferidas'])

    def test_borda_fisica_independe_da_colaboracao(self):
        self.run_ui(("Lado esquerdo","Sem laje"),("Pino alinhado diretamente",True),
                    ("Eixo a eixo até a viga • direito",1200.),("Inserir cargas por área",True))
        d=self.run_ui(("Operação • Sobrecarga",3.))
        self.assertEqual(d['borda']['distancia_mm'],0.)
        self.assertTrue(self.campo('Menor distância do eixo').disabled)
        self.assertAlmostEqual(d["conversao_cargas_area"]["linhas"][0]["linear_kNm"],1.8)
        self.assertEqual(d["situacao"],"REPROVADO")
        d["versão"]="0.8.4"
        d["formulario"].pop("concreto/origem_ec")
        d["formulario"].update({"borda/dist":310.,"borda/prova":"Caso de controle"})
        d=self.reabrir(d)
        self.assertEqual(d["borda"]["distancia_mm"],0.)
        self.assertEqual(d["situacao"],"REPROVADO")
        self.run_ui(("Lado esquerdo","Borda livre"))
        d=self.run_ui(("Eixo até a borda • esquerdo",310.),("Desprezar a colaboração",True))
        self.assertEqual(d["borda"]["distancia_mm"],310.)
        self.assertEqual(d["entrada_mm_MPa_kNm_kN"]["largura_esq"],0.)
        self.assertAlmostEqual(d["conversao_cargas_area"]["linhas"][0]["linear_kNm"],2.73)
        self.assertIn("Contribuição excluída",self.texto())
        self.assertEqual(self.reabrir(d),d)

    def test_borda_inconsistente_sem_alinhamento(self):
        self.run_ui(("Lado esquerdo","Sem laje"))
        d=self.run_ui(("Menor distância do eixo",310.))
        self.assertEqual(d["borda"]["faixa_mm"][1],73.)
        self.assertTrue(any("distância incompatível" in s for s in d['pendente']))
        self.assertNotEqual(d["situacao"],"ATENDE")
