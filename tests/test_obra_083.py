"""Regressões F07–F09. Os dados de obra e os de serviço têm combinações próprias."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import Perfil, cortante_aco, verifica
from catalogos import perfil_catalogo
from diagramas import MODELO
from fases import CENTRO, EXTERNO, TOPO, TRACIONADA, limite_fla, resistencia_aco
from interface_fases import conferir_pre_cura
from test_calculo import referencia


APP = Path(__file__).resolve().parents[1] / "app.py"
NOME = "W 310 × 38,7"


class Dominio(unittest.TestCase):
    def test_f07_material_do_perfil(self):
        p = perfil_catalogo(NOME)
        for fy in (450.01,500.,0.,-1.,float("inf"),float("nan")):
            with self.subTest(fy=fy):
                with self.assertRaisesRegex(ValueError,"450 MPa"):
                    verifica(replace(referencia(),fy=fy))
                with self.assertRaisesRegex(ValueError,"450 MPa"):
                    cortante_aco(p,fy)
                with self.assertRaisesRegex(ValueError,"450 MPa"):
                    resistencia_aco(p,NOME,fy,EXTERNO,mrd=100)
        self.assertGreater(cortante_aco(p,450),0)

    def test_f08_cb_apenas_na_expressao_geral_com_mesas_iguais(self):
        p = perfil_catalogo(NOME)
        for cb in (.999,5.001,10):
            with self.assertRaisesRegex(ValueError,"Cb fora"):
                resistencia_aco(p,NOME,345,CENTRO,lb=9000,cb=cb)
        self.assertAlmostEqual(resistencia_aco(p,NOME,345,CENTRO,lb=9000,cb=5)["mrd"],143.75198,places=4)
        self.assertGreater(resistencia_aco(p,NOME,345,TRACIONADA,lb=9000,m1=-50,m2=0,mcl=90)["cb"],5)
        self.assertEqual(resistencia_aco(p,NOME,345,TOPO,lb=9000,cb=6,c2=.4,zg=150)["cb"],6)

    def test_f08_teto_plastico_mesas_diferentes(self):
        p = Perfil.soldado(350,180,165,10,9,6)
        # Área acima = área abaixo, LN plástica a 149,25 mm da face inferior.
        y = 149.25
        zx = 1800*(y-5) + 3*((y-10)**2+(341-y)**2) + 1485*(345.5-y)
        limite = zx*345/1.1e6
        self.assertAlmostEqual(limite_fla(p,"Entrada manual",345),limite)
        with self.assertRaisesRegex(ValueError,"225,679"):
            resistencia_aco(p,"Entrada manual",345,EXTERNO,mrd=250)
        self.assertAlmostEqual(resistencia_aco(p,"Entrada manual",345,EXTERNO,mrd=limite)["mrd"],limite)

    def test_f09_fontes_e_sinais_sem_igualar_momentos_de_elu_e_els(self):
        campos = {"obra/positivo/0/msd/kN·m":75,"obra/negativo/0/msd/kN·m":0}
        dados = dict(campos=campos,momentos=[20,0,0],momentos_flecha=[(10,0)],els_apoios={},diagramas=None)
        self.assertFalse(conferir_pre_cura(False,**dados))
        self.assertIn("hipótese escorada",conferir_pre_cura(True,**dados)[0])
        dados["els_apoios"] = {"esquerdo":(-7,-5)}
        self.assertIn("momento negativo",conferir_pre_cura(False,**dados)[0])
        dados["els_apoios"] = {"esquerdo":(0,-5)}
        self.assertFalse(conferir_pre_cura(False,**dados))
        self.assertFalse(conferir_pre_cura(True,{},[0,55,0],[(0,0),(55,0)],{},None))
        for campo in ("obra/vsd","obra/flecha","obra/negativo/1/msd/kgf·m"):
            self.assertTrue(conferir_pre_cura(True,{campo:1},[],[],{},None))


class ObraNaTela(unittest.TestCase):
    def setUp(self):
        captura = patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False)
        self.baixar = captura.start()
        self.addCleanup(captura.stop)
        capturar_json = patch("streamlit.download_button",self.baixar)
        capturar_json.start()
        self.addCleanup(capturar_json.stop)
        self.a = AppTest.from_file(str(APP),default_timeout=50).run()

    def campo(self,rotulo,tipo="number_input"):
        return next(w for w in getattr(self.a,tipo) if w.label.startswith(rotulo))

    def preencher(self,**valores):
        for chave,v in valores.items():
            self.a.number_input(key="vm/0/"+chave).set_value(float(v))
        self.a.run()
        self.assertFalse(self.a.exception)

    def arquivo(self,prefixo="Exportar caso em JSON"):
        self.assertFalse(self.a.exception)
        arq = next(c.args[1] for c in reversed(self.baixar.call_args_list) if c.args[0]==prefixo)
        return arq() if callable(arq) else json.loads(arq)

    def test_f07_especificacao_em_fechamento_json_e_memoria(self):
        campo = self.campo("Especificação do aço", "text_input")
        self.assertIn("4.6.2.2.1", campo.help)
        campo.set_value("   ").run()
        self.assertTrue(any("especificação do aço" in v for v in self.arquivo()["verificacoes_externas_pendentes"]))
        aco = "Aço do ensaio · documento R02"
        self.campo("Especificação do aço", "text_input").set_value(aco).run()
        d = self.arquivo()
        self.assertEqual(d["formulario"]["perfil/especificacao"], aco)
        self.assertFalse(any("especificação do aço" in v for v in d["verificacoes_externas_pendentes"]))
        doc = Document(BytesIO(self.arquivo("Baixar memória em Word")))
        self.assertTrue(any(aco in c.text for t in doc.tables for r in t.rows for c in r.cells))
        self.a.file_uploader[0].upload("teste.json",json.dumps(d).encode(),"application/json").run()
        self.a.button[0].click().run()
        self.assertEqual(self.campo("Especificação do aço","text_input").value,aco)
        self.assertEqual(d,self.arquivo())

    def test_f07_sem_substituicao_do_material(self):
        self.campo("Perfil de aço","selectbox").select("W 200 × 26,6")
        self.campo("Nervuras em relação","radio").set_value("Paralelas")
        self.campo("Momento positivo máximo").set_value(280.)
        self.campo("Cortante máximo").set_value(310.)
        self.campo("Primeira estação").set_value(75.).run()
        self.campo("Espaçamento longitudinal").set_value(150.)
        self.campo("fy do perfil").set_value(500.).run()
        invalido = self.arquivo()
        self.assertEqual(invalido["formulario"]["fy do perfil (MPa)"],500.)
        self.assertNotIn("verificações",invalido)
        self.assertIn("450 MPa",invalido["pendente"][0])
        self.assertFalse(self.a.success)
        self.campo("fy do perfil").set_value(450.).run()
        self.assertTrue(any("Momento positivo" in w.value and "Cortante vertical" in w.value for w in self.a.error))

    def test_f08_trecho_positivo_omitido_e_fator_invalido(self):
        self.campo("Vão da viga").set_value(9000.)
        pos,neg = "obra/positivo/0/","obra/negativo/0/"
        self.preencher(**{pos+"msd/kN·m":0,neg+"msd/kN·m":125,"obra/vsd":120})
        self.a.selectbox(key="vm/0/"+neg+"estabilidade").select(TRACIONADA).run()
        self.preencher(**{neg+"lb":9000,neg+"m2/kN·m":-125,neg+"mcl/kN·m":250})
        dados = self.arquivo()
        self.assertTrue(any("MCL = +250" in msg for msg in dados["pendente"]))
        reprova = next(q for q in dados["construção"] if "teto" in q[0])
        self.assertAlmostEqual(reprova[2],615400*345/1.1e6)
        self.assertTrue(any("REPROVADO" in w.value and "MCL" in w.value for w in self.a.error))
        self.preencher(**{neg+"m2/kN·m":100,neg+"mcl/kN·m":75,pos+"msd/kN·m":90})
        self.a.selectbox(key="vm/0/"+pos+"estabilidade").select(CENTRO).run()
        self.preencher(**{pos+"lb":2000,pos+"cb":1})
        self.assertTrue(any("M2 = +100" in msg for msg in self.arquivo()["pendente"]))
        self.preencher(**{pos+"msd/kN·m":150})
        self.assertFalse(any("M2 = +100" in msg for msg in self.arquivo()["pendente"]))
        self.preencher(**{pos+"lb":9000,pos+"cb":10,neg+"msd/kN·m":0})
        dados = self.arquivo()
        self.assertTrue(any("Cb fora" in msg for msg in dados["pendente"]))
        self.assertFalse(any("positivo" in q[0] for q in dados["construção"]))

    def test_f08_mrd_externo_de_perfil_assimetrico(self):
        self.campo("Perfil de aço","selectbox").select("Entrada manual")
        self.preencher(**{"obra/positivo/0/msd/kN·m":240,"obra/negativo/0/msd/kN·m":0,"obra/vsd":120})
        self.a.selectbox(key="vm/0/obra/positivo/0/estabilidade").select(EXTERNO).run()
        self.preencher(**{"obra/positivo/0/mrd/kN·m":250,"Altura d (mm)":350,
            "Largura da mesa inferior (mm)":180,"Largura da mesa superior (mm)":165,
            "Espessura da mesa inferior (mm)":10,"Espessura da mesa superior (mm)":9,
            "Espessura da alma (mm)":6})
        dados = self.arquivo()
        self.assertTrue(any("225,679" in v for v in dados["pendente"]))
        # A entrada externa inválida de 250 não constitui uma resistência.
        # A partir da revisão 0.8.19, o limite independente de 225,679 já
        # demonstra a reprovação de 240, inclusive para mesas desiguais.
        linha, = [q for q in dados["construção"] if "positivo" in q[0]]
        self.assertIn("teto da seção", linha[0])
        self.assertIn("pendente", linha[0])
        self.assertEqual(linha[1],240.)
        self.assertAlmostEqual(linha[2],225.679,3)
        self.assertEqual(dados["situacao"], "REPROVADO")

    def test_f09_conciliacao_na_memoria_e_invalida_ao_mudar_a_fase(self):
        self.campo("Especificação do aço", "text_input").set_value("Aço de teste / R01")
        self.campo("Vão da viga").set_value(8000.)
        self.campo("Condição construtiva","selectbox").select("Escorada conforme L.1.1.2 g")
        self.campo("Pinos por estação","selectbox").select(2)
        self.campo("A envoltória tem","selectbox").select("Não")
        for rotulo in ("Confirmei que não há","Inserir momentos de serviço","Conferir flecha (ELS)"):
            self.campo(rotulo,"checkbox").check()
        self.preencher(**{"obra/positivo/0/msd/kN·m":0,"obra/negativo/0/msd/kN·m":0,"obra/vsd":0})
        self.campo("Pré-cura no perfil").set_value(55.)
        self.campo("M de carga uniforme em todo o vão · Pré-cura").set_value(55.).run()
        self.campo("Confirmei no modelo","checkbox").check().run()
        for rotulo in ("Modelo e combinações","Origem do Ec informado","Conectores, costura e ligações","Laje e verificações de serviço"):
            self.campo(rotulo,"text_input").set_value("Ensaio, documento simulado")
        self.a.run()
        self.assertFalse(self.a.success)
        self.assertTrue(any("conciliação" in v for v in self.arquivo()["verificacoes_externas_pendentes"]))
        doc = Document(BytesIO(self.arquivo("Baixar memória em Word")))
        self.assertTrue(any("PENDENTE" in p.text for p in doc.paragraphs))
        # Testa a confirmação com uma parcela residual pequena e esforço de obra do mesmo sinal.
        self.campo("Pré-cura no perfil").set_value(.1)
        self.campo("M de carga uniforme em todo o vão · Pré-cura").set_value(.1)
        self.preencher(**{"obra/positivo/0/msd/kN·m":.14,"obra/vsd":.1})
        self.a.selectbox(key="vm/0/obra/positivo/0/estabilidade").select(CENTRO).run()
        self.preencher(**{"obra/positivo/0/lb":2000})
        self.campo("Confirmei no modelo","checkbox").check().run()
        for rotulo in ("Modelo e combinações","Origem do Ec informado","Conectores, costura e ligações","Laje e verificações de serviço","Conciliação da pré-cura"):
            self.campo(rotulo,"text_input").set_value("Modelo fictício R01, ELU 01, ELS 02")
        self.a.run()
        self.campo("O responsável conferiu","checkbox").check().run()
        self.assertTrue(self.a.success)
        self.assertIn("pre_cura",self.arquivo()["referencias_fechamento"]["referencias"])
        self.campo("Pré-cura no perfil").set_value(.2).run()
        self.assertFalse(self.a.success)
        self.assertNotIn("pre_cura",self.arquivo()["referencias_fechamento"]["referencias"])

    def test_f09_csv_assinado(self):
        self.campo("Conferir flecha (ELS)","checkbox").check()
        self.preencher(**{"obra/positivo/0/msd/kN·m":0,"obra/negativo/0/msd/kN·m":0,"obra/vsd":0})
        self.campo("Como verificar a flecha","radio").set_value("Calcular com diagramas por fase (CSV)").run()
        csv = MODELO+"aco;0;3250;-35;55;8581\naco;3250;6500;55;-5;8581\n"
        self.campo("Diagramas de serviço","file_uploader").upload("a.csv",csv.encode(),"text/csv").run()
        self.campo("Origem dos diagramas","text_input").set_value("Ensaio").run()
        self.campo("Confirmar diagramas","button").click().run()
        dados = self.arquivo()
        self.assertEqual(dados["resultado_diagramas_els"]["extremos_pre_cura_kNm"],[-35.,55.])
        self.assertEqual(len(dados["alertas_pre_cura"]),2)
        self.assertTrue(all("CSV da fase de aço" in v for v in dados["alertas_pre_cura"]))
