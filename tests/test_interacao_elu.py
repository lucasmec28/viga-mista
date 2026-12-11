import unittest
import json
from unittest.mock import patch
from io import BytesIO
from pathlib import Path
from docx import Document
from streamlit.testing.v1 import AppTest
from dataclasses import replace
from interacao import MODELO, ler_regioes, verificar_lote
from calculo import Caso, verifica
from catalogos import perfil_catalogo


def principal():
    return Caso(perfil_catalogo("W 310 × 44,5"),6500,345,28,27000,50,110,812.5,812.5,134,
                True,19,450,95,105,10,1,0,250,100,0,True,250,95.359398,118.638164,
                2166.667,True,1100.1927,4830.9076)


class InteracaoELU(unittest.TestCase):
    def test_reprova_com_pico_menor_e_menos_studs(self):
        # Primeiro caso reproduz a planilha de referência. O segundo conserva Le, mas
        # desloca os pontos de momento nulo, simulando a perda de um pino com pico menor.
        c=principal()
        r=verifica(c)
        self.assertAlmostEqual(r["eta"],.3219,places=4)
        self.assertAlmostEqual(r["eta_min"],.28,places=6)
        dados=MODELO+"referencia;1100,1927;2166,667;4830,9076;95,359398\nregressao;1400;2166,667;5130,7149;80\n"
        lot=verificar_lote(c,ler_regioes(dados,c.vao))
        e,d=lot[2:]
        self.assertEqual(e["n"],3)
        self.assertAlmostEqual(e["eta"],.241425,places=4)
        self.assertEqual(e["minimo_pinos"],4)
        self.assertAlmostEqual(e["minimo"],.28)
        self.assertFalse(e["atende"])
        self.assertTrue(d["atende"])
        self.assertLess(e["msd_kNm"],e["mrd_kNm"])

    def test_sem_studs_mostra_reprovacao(self):
        r=verifica(replace(principal(),nulo_esq=2100.0))
        e,d=r["interacao_trechos"]
        self.assertEqual(e["eta"],0)
        self.assertEqual(e["n"],0)
        self.assertFalse(e["atende"])
        self.assertGreater(d["n"],0)

    def test_ambos_os_ramos_normativos(self):
        c=replace(principal(),nulo_esq=0,nulo_dir=6500,x_max=3250)
        base=verifica(c)
        self.assertAlmostEqual(base["eta_min"],.28,places=7)
        r=verifica(replace(c,msd=.95*base["mrd"]))
        self.assertAlmostEqual(r["eta_min"],.4018628186,places=8)

    def test_espelho_troca_lado_sem_mudar_interacao(self):
        c=replace(principal(),primeira=125.0)
        e,p,d=1400.,2166.667,5130.7149
        a,b=verificar_lote(c,[("A",e,p,d,80)])
        x,y=verificar_lote(c,[("B",c.vao-d,c.vao-p,c.vao-e,80)])
        self.assertEqual((a["n"],b["n"]),(y["n"],x["n"]))
        self.assertAlmostEqual(a["eta"],y["eta"])
        self.assertAlmostEqual(b["eta"],x["eta"])

    def test_rejeita_ambiguidades(self):
        c=principal()
        for linhas in ("A;0;200;7000;100\n","A;0;100;300;nan\n",
                       "A;0;100;300;10\nA;200;250;600;20\n",
                       "A;0;100;300;10\nA;0;100;300;10\n", "A;0;100;300;0\n",
                       "A;0;300;300;10\n","A;0;100;300;10;extra\n",""):
            with self.subTest(linhas=linhas), self.assertRaises(ValueError):
                ler_regioes(MODELO+linhas,c.vao)

    def test_varias_regioes_sem_juntar_combinacoes(self):
        c=principal()
        linhas=ler_regioes(MODELO+"A;0;1200;2800;30\nA;3000;4800;6500;25\nB;0;1200;2800;20\n",c.vao)
        r=verificar_lote(c,linhas)
        self.assertEqual([t["combinacao"] for t in r],["A","A","A","A","B","B"])
        self.assertEqual(r[0]["n"],r[4]["n"])


class InterfaceInteracao(unittest.TestCase):
    def test_lote_reprova_no_app_e_word_e_reabre_json(self):
        app=Path(__file__).resolve().parents[1]/"app.py"
        campo=lambda a,k,p: next(x for x in getattr(a,k) if x.label.startswith(p))
        dados=MODELO+"COMB-CURTA;3150;3250;6250;1\n"
        with patch("streamlit.download_button",return_value=False) as download, \
             patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False) as col_download:
            a=AppTest.from_file(str(app),default_timeout=30).run()
            campo(a,"text_area","Regiões positivas ELU").set_value(dados).run()
            self.assertFalse(a.exception)
            self.assertTrue(any("REPROVADO" in x.value and "COMB-CURTA" in x.value for x in a.error))
            quadro=next(k.value for k in a.dataframe if "Combinação" in k.value.columns)
            linha=quadro[(quadro["Combinação"]=="COMB-CURTA") & (quadro["Lado"]=="esquerdo")].iloc[0]
            self.assertEqual(linha["Studs disponíveis"],0)
            self.assertEqual(linha["Resultado"],"Não atende")
            exp=json.loads([v.args[1] for v in download.call_args_list if v.args[0]=="Exportar caso em JSON"][-1])
            word=[v.args[1] for v in col_download.call_args_list if v.args[0]=="Baixar memória em Word"][-1]()
            doc=Document(BytesIO(word))
            self.assertTrue(any("Interação mínima por trecho" in p.text for p in doc.paragraphs))
            self.assertTrue(any("COMB-CURTA" in c.text for t in doc.tables for r in t.rows for c in r.cells))
            b=AppTest.from_file(str(app),default_timeout=30).run()
            b.file_uploader[0].upload("caso.json",json.dumps(exp).encode(),"application/json").run()
            campo(b,"button","Importar caso").click().run()
            self.assertFalse(b.exception)
            self.assertEqual(campo(b,"text_area","Regiões positivas ELU").value,dados.strip())
            self.assertTrue(any("COMB-CURTA" in x.value for x in b.error))
            campo(b,"text_area","Regiões positivas ELU").set_value(MODELO+"invalida;0;8000;8001;1").run()
            self.assertFalse(b.exception)
            self.assertTrue(any("Interação em lote" in x.value for x in b.warning))

if __name__=="__main__":
    unittest.main()
