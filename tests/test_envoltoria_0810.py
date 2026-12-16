"""Tensões raras. Controle analítico, persistência e equações nas duas fibras."""
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil, verifica
from envoltoria import MODELO, envoltoria_positiva, ler_tensoes
from fechamento import situacao, tensoes_elasticas_positivas
from interface_fases import BIAP, FIXA
from memoria import pdf, word
from rastreio import origem_json
from test_memorias_082 import blocos, equacoes


# q = 9,5 kN/m antes da cura e P = 40 kN em x = 3 m na fase de longa duração.
CSV = MODELO + ("R1;0;0;0;0\nR1;1500;17,8125;0;15\nR1;3000;14,25;0;30\n"
                "R1;3500;8,3125;0;15\nR1;4000;0;0;0")


class Tensoes(TestCase):
    def setUp(self):
        self.c = Caso(Perfil.soldado(150.,100.,100.,7.,7.,5.),4000.,250,30,28000.,50,140,
                      1700,1700,125,True,19,420,110,120,10,1,0,100,50,0,True,None,60,65,3000,False)
        self.r = verifica(self.c)

    def avaliar(self, texto=CSV):
        return envoltoria_positiva(self.c,self.r,ler_tensoes(texto,0,4000))

    def test_duas_secoes_usuais_passam_e_envoltoria_reprova(self):
        # Mpré=76u(1-u) e Mlonga=40u até u=0,75 para u=x/L.
        for momentos in ([19,0,20],[14.25,0,30]):
            self.assertLess(max(map(abs,tensoes_elasticas_positivas(self.c,self.r,momentos))),250)
        dados = self.avaliar()["mesas"]
        self.assertAlmostEqual(dados["inferior"]["x_mm"],2424.31589546,6)
        self.assertAlmostEqual(dados["inferior"]["sigma_MPa"],254.99910103,6)
        self.assertAlmostEqual(dados["superior"]["x_mm"],1912.98838599,6)
        self.assertAlmostEqual(dados["superior"]["sigma_MPa"],-158.77601514,6)
        checks = [(mesa,abs(t["sigma_MPa"]),250,"MPa","") for mesa,t in dados.items()]
        self.assertEqual(situacao(checks,[],[]),"REPROVADO")

    def test_combinacoes_distintas_e_extremo_no_no(self):
        # Pré-cura triangular com pico na fronteira de dois trechos lineares.
        d = self.avaliar(CSV+"\nR2;0;0;0;0\nR2;500;10;0;0\nR2;1000;20;0;0\n"
                        "R2;2500;10;0;0\nR2;4000;0;0;0")
        self.assertEqual((d["combinacoes"],d["trechos"]),(2,4))
        self.assertEqual(d["mesas"]["inferior"]["combinacao"],"R1")
        superior = d["mesas"]["superior"]
        self.assertEqual((superior["combinacao"],superior["x_mm"]),("R2",1000))
        self.assertEqual(superior["momentos_kNm"],[20,0,0])

    def test_recusa_lacunas_mudanca_de_sinal_e_troca_de_unidade(self):
        for texto in (MODELO,CSV.replace("kNm","kgfm"),CSV.replace("17,8125","nan"),
                      CSV.replace("14,25","-1"),CSV.replace("1500","1600"),
                      CSV.replace("4000","3999"),CSV.replace("3500","3000"),
                      CSV.split("R1;3500")[0]+"R1;4000;0;0;0",
                      CSV.replace("17,8125","1"),CSV.replace("4000;0","4000;1"),
                      MODELO+"A;0;0;0;0\nA;2000;0;0;0\nA;4000;0;0;0"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                self.avaliar(texto)
        with self.assertRaisesRegex(ValueError,"completa"):
            envoltoria_positiva(self.c,dict(self.r,eta=.99),ler_tensoes(CSV,0,4000))
        with self.assertRaises(ValueError):
            origem_json(json.dumps({"envoltoria_tensoes_csv":[1,2,3]}))

    def test_memorias_e_equacoes(self):
        env = self.avaliar()
        checks = self.r["checks"] + [("Tensão de serviço no aço • mesa "+mesa,abs(t["sigma_MPa"]),
                                      250,"MPa","L.1.2.3") for mesa,t in env["mesas"].items()]
        for nivel in ("Simplificada","Detalhada","Completa"):
            itens = blocos(self.c,self.r,checks,dict(envoltoria_tensoes=env),nivel)
            doc = Document(BytesIO(word(itens)))
            texto = " ".join(c.text for t in doc.tables for linha in t.rows for c in linha.cells)
            for v in ("R1","2.424,316","1.912,988","254,9991","-158,7760"):
                self.assertIn(v,texto)
            if nivel == "Completa":
                valores = equacoes(itens)
                self.assertAlmostEqual(valores["σ_inf"],254.99910103,6)
                self.assertAlmostEqual(valores["σ_sup"],-158.77601514,6)
            else:
                self.assertTrue(pdf(itens).startswith(b"%PDF"))

    def test_tela_recalcula_json_e_separa_vinculos(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=45)
        def campo(tipo,prefixo):
            return next(item for item in getattr(app,tipo) if item.label.startswith(prefixo))
        def rodar():
            with patch("streamlit.download_button",return_value=False) as capturar:
                app.run()
                self.assertFalse(app.exception)
            return json.loads(next(c.args[1] for c in capturar.call_args_list if c.args[0]=="Exportar caso em JSON"))
        rodar()
        campo("selectbox","Perfil de aço").set_value("W 200 × 31,3")
        campo("selectbox","Pinos por estação").set_value(2)
        campo("checkbox","Inserir momentos de serviço").check()
        rodar()
        csv = MODELO+"A;0;0;0;0\nA;3250;200;0;0\nA;6500;0;0;0"
        campo("text_area","Envoltória de tensões").set_value(csv)
        d = rodar()
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual(d["envoltoria_tensoes_csv"],csv)
        self.assertEqual(d["envoltoria_tensoes"]["mesas"]["inferior"]["x_mm"],3250.)
        alterado = dict(d,envoltoria_tensoes={"invalido":True})
        app.file_uploader[0].upload("caso.json",json.dumps(alterado).encode(),"application/json")
        rodar()
        campo("button","Importar caso").click()
        self.assertEqual(rodar(),d)
        campo("selectbox","Vínculos da viga").set_value(FIXA)
        self.assertFalse(rodar()["envoltoria_tensoes_csv"])
        campo("selectbox","Vínculos da viga").set_value(BIAP)
        self.assertEqual(rodar()["envoltoria_tensoes"],d["envoltoria_tensoes"])
        campo("text_area","Envoltória de tensões").set_value(MODELO)
        falha = rodar()
        self.assertIsNone(falha["envoltoria_tensoes"])
        self.assertTrue(any("Tensões ELS" in msg for msg in falha["pendente"]))
        campo("text_area","Envoltória de tensões").set_value("")
        self.assertFalse(rodar()["envoltoria_tensoes_csv"])
        self.assertIsNotNone(campo("number_input","Pré-cura no perfil"))
