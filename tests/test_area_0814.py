import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from cargas_area import ACAO_AREA

class Cargas(TestCase):
    def setUp(self):
        self.saida=self.enterContext(patch('streamlit.download_button',return_value=False))
        self.app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=45)
        self.inicial=self.rodar()
        self.opcao('Inserir cargas por área').check()
        self.rodar()
        for (_,fase,classe),q in zip(ACAO_AREA,(-1.,0.,2.75,4.75)):
            self.opcao(f'{fase} • {classe} (kN/m²)').set_value(q)
        self.com_cargas=self.rodar()

    def opcao(self,nome):
        return next(t for t in self.app if t.type in ('checkbox','number_input','button','selectbox') and t.label.startswith(nome))

    def rodar(self):
        self.saida.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in self.saida.call_args_list if c.args[0]=='Exportar caso em JSON'))

    def abrir(self,d):
        self.app.file_uploader[0].upload('viga.json',json.dumps(d).encode(),'application/json')
        self.rodar()
        self.opcao('Importar caso').click()
        return self.rodar()

    def alternar(self,estado):
        self.opcao('Inserir cargas por área').set_value(estado)
        return self.rodar()

    def test_reabre_e_recalcula_faixa(self):
        for original in (True,False):
            if not original:
                self.assertEqual(self.abrir(self.com_cargas),self.com_cargas)
            self.assertNotIn('cargas_area_entradas',self.alternar(False))
            self.rodar()
            self.opcao('Eixo a eixo até a viga • esquerdo').set_value(2000.)
            self.rodar()
            d=self.alternar(True)
            self.assertTrue(any('Cargas por área recuperadas' in t.value for t in self.app.info))
            self.assertEqual(d['cargas_area_entradas'],self.com_cargas['cargas_area_entradas'])
            self.assertAlmostEqual(d['conversao_cargas_area']['linhas'][3]['linear_kNm'],4.75*1.8125)

    def test_outra_viga_nao_herda_rascunho(self):
        self.alternar(False)
        self.abrir(self.inicial)
        self.assertTrue(all(v is None for v in self.alternar(True)['cargas_area_entradas'].values()))
