"""A ausência de MRd não suprime a falha de interação completa."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from calculo import Caso, Perfil, InteracaoSemFlexao, verifica
from equacoes import pico_flexao_lote
from interacao import MODELO_CORTE, verificar_lote
from memoria import resumo_flexao_lote


def exemplo():
    return Caso(Perfil.soldado(300,200,140,20,10,6),6500,345,30,27000,50,110,500,500,
                134,False,19,450,95,105,10,2,57.5,305,100,80,False,305,20,90,300,False,
                largura_por_vao=True,exige_completa=True,fundo_livre=134,passo_nervuras=305,desvio_stud=0)


class LinhaNeutra(TestCase):
    def test_criterio_independente_e_espelho(self):
        for x, lado in [(300, 0), (6100, 1)]:
            c = replace(exemplo(), x_max=x)
            with self.assertRaisesRegex(InteracaoSemFlexao, 'mesa inferior') as exc:
                verifica(c)
            r = exc.exception.dados
            self.assertIsNone(r['mrd'])
            t = r['interacao_trechos'][lado]
            self.assertEqual((t['n'],t['minimo_pinos'],t['minimo_pinos_agrupados']),(2,17,18))
            self.assertAlmostEqual(t['eta'], .11908207)
            self.assertFalse(t['atende'])
            with self.assertRaises(ValueError) as parcial:
                verifica(replace(c, exige_completa=False))
            self.assertNotIsInstance(parcial.exception, InteracaoSemFlexao)

    def test_pico_de_flexao_independente_do_critico_de_interacao(self):
        a,b = ('A',0,300,6500,20),('B',0,3250,6500,120)
        for regioes in [[a],[b,a],[a,b]]:
            pendencias = []
            lote = verificar_lote(exemplo(),regioes,pendencias=pendencias,incluir_sem_mrd=True)
            self.assertEqual(len(lote),2*len(regioes))
            self.assertIn("mesa inferior",pendencias[0])
            meta = dict(interacao_lote=lote)
            if b in regioes:
                self.assertAlmostEqual(pico_flexao_lote(meta)['mrd_kNm'],513.347693,5)
                self.assertIn("pendente",resumo_flexao_lote(meta))
            else:
                self.assertIsNone(pico_flexao_lote(meta))
                self.assertIn("fora do domínio",resumo_flexao_lote(meta))

    def test_tela_e_json(self):
        a = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'), default_timeout=60)
        def widget(lista,nome):
            return next(w for w in lista if w.label.startswith(nome))
        def rodar():
            with patch('streamlit.download_button',return_value=False) as saida:
                a.run()
                self.assertFalse(a.exception)
                j = json.loads(next(x.args[1] for x in saida.call_args_list if x.args[0]=="Exportar caso em JSON"))
                self.assertEqual(j['situacao'],'REPROVADO')
                self.assertTrue(any('mesa inferior' in x for x in j['pendente']))
                return j
        a.run()
        widget(a.selectbox,'Perfil de aço').select('Entrada manual')
        widget(a.selectbox,'Pinos por estação').select(2)
        a.run()
        for w in a.number_input:
            for rotulo,valor in [('Altura d (mm)',300.),('Largura da mesa inferior',200.),
                                 ('Largura da mesa superior',140.),('Espessura da mesa inferior',20.),
                                 ('Espessura da mesa superior',10.),('Espessura da alma',6.),
                                 ('Eixo a eixo até a viga',1000.)]:
                if w.label.startswith(rotulo):
                    w.set_value(valor)
        csv = MODELO_CORTE+'EX;0;300;6500;20;90'
        for outras in ('','\nOK;0;3250;6500;120;90'):
            widget(a.text_area,'Regiões positivas ELU').set_value(csv+outras)
            j = rodar()
            self.assertIsNone(j['interacao_lote_critico']['mrd_kNm'])
            self.assertEqual(j['interacao_lote_critico']['n'],2)
            self.assertEqual(bool(j['interacao_lote_flexao']), bool(outras))
        widget(a.text_area,'Regiões positivas ELU').set_value('')
        widget(a.checkbox,'Momento máximo no meio do vão').uncheck()
        widget(a.number_input,'Momento positivo máximo de cálculo').set_value(20.)
        a.run()
        widget(a.number_input,'Distância do apoio esquerdo a M máximo').set_value(300.)
        self.assertEqual(rodar()['interacao_parcial_por_trecho'][0]['n'],2)
