"""Reprodução em interface, com os downloads reais capturados em memória."""
from pathlib import Path
from unittest.mock import patch
import json
import unittest

from streamlit.testing.v1 import AppTest

from arquivos import VERSAO
from fechamento import ESTUDO, MODO


class Fluxo086(unittest.TestCase):
    def setUp(self):
        self.botao = self.enterContext(patch('streamlit.download_button', return_value=False))
        self.tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=40)
        self.rodar()

    def rodar(self, campos=None):
        for chave,valor in (campos or {}).items():
            opcoes=[i for tp in ('number_input','checkbox','text_input','radio','selectbox')
                    for i in self.tela.get(tp) if (i.key or '').startswith("vm/0/"+chave)]
            self.assertEqual(len(opcoes),1,chave)
            opcoes[0].set_value(valor)
        self.botao.reset_mock()
        self.tela.run()
        self.assertFalse(self.tela.exception)
        return json.loads(next(c.args[1] for c in self.botao.call_args_list if c.args[0]=='Exportar caso em JSON'))

    def test_conversao_085_recalcula_laco_mesmo_com_resultado_salvo(self):
        self.rodar({'Vão da viga':9760., 'Perfil de aço':'W 200 × 22,5','msdkN':50.,
                    'Cortante máximo':45., 'Pino alinhado':True, 'ladoesquerdo':'Borda livre',
                    'origem_bF/':'Calcular pelas cotas do trapézio','posição_pino':'Informar eₘₕ medido',
                    'Primeira estação':152.5})
        d=self.rodar({'fundo_bF/':95.,'topo_bF/':120.2,'Menor eₘₕ':38.6,'borda/n_laco':2,
                      'borda/area_laco':157.08,'borda/diam_laco':10.,'borda/aba_laco':25.})
        self.assertEqual(d['situacao'],'REPROVADO')
        d['versão']='0.8.5'
        d['situacao']='ATENDE'
        d['externos_confirmados']=True
        d['borda']['laco']['TSd_kN']=61.2422
        d['resistencia_pino']['Rp_max']=.6
        self.tela.file_uploader[0].set_value(('antigo.json',json.dumps(d).encode(),'application/json'))
        self.rodar({'msdkN':57.})
        next(b for b in self.tela.button if b.label=='Importar caso').click()
        novo=self.rodar()
        self.assertEqual(novo["versão"],VERSAO)
        self.assertEqual(novo["formulario"],d["formulario"])
        self.assertEqual(novo["situacao"],"REPROVADO")
        self.assertFalse(novo['externos_confirmados'])
        self.assertAlmostEqual(novo["borda"]["laco"]["TSd_kN"],76.552758986,places=7)
        self.assertEqual(novo["resistencia_pino"]["Rp_max"],.75)

    def test_margem_estreita_mostra_decisao_e_precisao(self):
        self.rodar({'Nervuras em':'Paralelas'})
        d=self.rodar({'Espaçamento longitudinal':120.,'Cortante máximo':250.,'msdkN':372.03})
        linha=d['verificações'][0]
        self.assertEqual(linha['Resultado'],'Não atende')
        self.assertNotEqual(linha['Solicitante ou requerido'],linha['Resistente ou disponível'])
        self.assertGreater(float(linha['Razão'].replace(',','.')),1)
        self.assertGreater(float(next(x.value for x in self.tela.metric if x.label.startswith('Utilização')).replace(',','.')),1)

    def test_estudo_ambas_as_mesas_se_interacao_completa(self):
        self.rodar({MODO:ESTUDO,'Perfil de aço':'Entrada manual','Vão da viga':8400.,
                    'Altura total da laje':125.,'Eixo a eixo até a viga • esquerdo':1800.,
                    'Eixo a eixo até a viga • direito':1800.,'Módulo do concreto Ec':32000.,
                    'Nervuras em':'Paralelas','Inserir momentos de serviço':True})
        d=self.rodar({'Altura d (mm)':440.,'Largura da mesa superior':170.,'Largura da mesa inferior':210.,
                      'Espessura da mesa inferior':15.,'Espessura da mesa superior':12.,'Espessura da alma':9.,
                      'Espaçamento longitudinal':120.,'Primeira estação':60.,
                      'Pré-cura no perfil':430.,'Pós-cura de curta':15.,'Pós-cura de longa':10.})
        tensoes=[x for x in d['verificações'] if x['Verificação'].startswith('Tensão de serviço no aço')]
        self.assertEqual([x['Solicitante ou requerido'] for x in tensoes],['306,95','374,79'])
        self.assertEqual([x['Resultado'] for x in tensoes],['Atende','Não atende'])
        d=self.rodar({'Espaçamento longitudinal':300.})
        self.assertTrue(any('mesa superior' in x for x in d['verificacoes_externas_pendentes']))
        self.assertFalse(any('Tensão de serviço no aço' in x['Verificação'] for x in d['verificações']))
