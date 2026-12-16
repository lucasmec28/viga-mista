"""Reprovação de apoios preservada e triagem de rigidez no ELS."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from servico import conferir_inercias
from formatacao import num


class Parciais(TestCase):
    def test_inercia_maior_que_a_positiva_em_incremento_negativo(self):
        for fator,sinal in ((1,False),(10,True)):
            valores = {"curta":[(0.,4000.,-25.,-25.,2082.575733*fator)]}
            linhas,avisos,erros=conferir_inercias(valores,{"curta":6780.332886},num)
            self.assertFalse(erros)
            self.assertEqual(bool(avisos),sinal)
            self.assertEqual(linhas[0]["alerta"],sinal)

    def test_apoios_independem_do_pino(self):
        saida=self.enterContext(patch("streamlit.download_button",return_value=False))
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=45)
        def rodar():
            saida.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            return json.loads(next(x.args[1] for x in saida.call_args_list if x.args[0]=="Exportar caso em JSON"))
        rodar()
        app.selectbox(key="vm/0/Fornecedor").select("CISER • linha 177 / SD")
        app.selectbox(key="vm/0/Vínculos da viga na fase final").select("Engastada / tramo contínuo com momentos negativos")
        app.number_input(key="vm/0/Vão da viga entre eixos de apoio (mm)").set_value(6000.)
        rodar()
        for n,v in {"positivo/kN·m":120.,"vsd":240.,"zero_e":1267.949,"zero_d":4732.051,
                    "xmax":3000.,"esquerdo/msd/kN·m":240.,"direito/msd/kN·m":240.}.items():
            app.number_input(key="vm/0/final/"+n).set_value(v)
        rodar()
        for lado in ("esquerdo","direito"):
            app.selectbox(key="vm/0/final/"+lado+"/estabilidade").select("Mesa comprimida continuamente contida")
        rodar()
        for lado in ("esquerdo","direito"):
            app.text_input(key="vm/0/final/"+lado+"/prova_contencao").set_value("Contenção sintética")
        parcial=rodar()
        self.assertEqual(parcial["situacao"],"REPROVADO")
        self.assertTrue(any("CISER" in m for m in parcial["pendente"]))
        self.assertEqual(len(parcial["apoios_aco_parciais"]),2)
        self.assertTrue(any("nos apoios de aço" in m.value for m in app.error))
        for linha in parcial["apoios_aco_parciais"]:
            self.assertEqual(linha[1],240.)
            self.assertAlmostEqual(linha[2],193.01181818)
