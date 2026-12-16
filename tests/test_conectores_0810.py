"""Espaçamentos nas duas direções e consistência de Rp com a abertura real."""
from dataclasses import replace
from io import BytesIO
import json
from math import nextafter, inf
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
import streamlit as st
from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil, folgas_pino, verifica
from catalogos import largura_trapezio
from equacoes import avaliar
from fechamento import situacao
from medidas import faixa_transversal
from memoria import pdf, word
from test_memorias_082 import blocos, texto_memoria


def mesa_larga(**alteracoes):
    c = Caso(Perfil.soldado(900,1000,1000,60,60,16),12200,250,25,24000,50,110,
             1200,1200,134,False,19,450,95,105,10,2,57.5,305,152.5,900,
             False,None,500,300,6100,True,exige_completa=True,
             passo_nervuras=305,fundo_livre=134)
    return replace(c, **alteracoes)


class Conectores(TestCase):
    def test_limites_transversais_e_faixa_de_projeto(self):
        for paralelo, h, teto in ((False,110,880), (False,120,915), (True,120,960)):
            with self.subTest(paralelo=paralelo, altura=h):
                # A nervura larga na variante paralela é sintética e isola a regra de 8H.
                fundo = 990 if paralelo else 134
                c = mesa_larga(paralelo=paralelo, altura_laje=h, fundo_livre=fundo,
                               passo_nervuras=None, afast_transv=teto)
                self.assertEqual(faixa_transversal(1000,fundo,None,2,altura_laje=h,
                                                   paralelo=paralelo), (76,teto))
                for delta in (-.01, 0., .01):
                    r = verifica(replace(c, afast_transv=teto+delta))
                    check = next(t for t in r['checks'] if t[0]=='Espaçamento transversal máximo')
                    self.assertEqual(check[1:],(teto+delta,teto,'mm','L.4.3.3'))
                    self.assertEqual(situacao(r['checks'], [], []), 'REPROVADO' if delta>0 else 'ATENDE')
        # Uma estação com um único pino não tem espaçamento transversal.
        r = verifica(mesa_larga(pinos_linha=1, afast_transv=0))
        self.assertFalse(any(t[0].startswith('Espaçamento transversal') for t in r['checks']))
        self.assertEqual(faixa_transversal(165,160,127,2,desvio_fundo=11,folga=10,
                                           altura_laje=110,paralelo=True), (76,86))
        self.assertEqual(faixa_transversal(155.2,None,None,2,desvio_mesa=5.3,folga=3.4,
                                           altura_laje=110,paralelo=False), (76,118.8))

    def test_reprovacao_na_memoria_e_expressao_recalculavel(self):
        for h, st_mm, teto in ((110,900,880), (120,930,915)):
            c = mesa_larga(altura_laje=h, afast_transv=st_mm)
            r = verifica(c)
            self.assertEqual([n for n,s,d,*_ in r['checks'] if s>d],
                             ['Espaçamento transversal máximo'])
            for nivel in ('Simplificada','Detalhada','Completa'):
                b = blocos(c, r, r['checks'], {}, nivel)
                texto = texto_memoria(b)
                self.assertIn('critério conservador', texto)
                self.assertIn(f'Faixa admissível de 76,00 a {teto},00 mm', texto)
                self.assertIn('Espaçamento transversal máximo', texto)
                self.assertTrue(Document(BytesIO(word(b))).paragraphs[2].text.startswith('REPROVADO'))
                if nivel != 'Completa':
                    self.assertTrue(pdf(b).startswith(b'%PDF'))
            _, _, a, d, v, sol, res, _ = next(x for tipo,x in b if tipo=='criterio'
                                               and x[0]=='Espaçamento transversal máximo')
            self.assertEqual((avaliar(a,v),avaliar(d,v)), (sol,res))
            self.assertEqual((avaliar(a,{**v,'s_t':123}),avaliar(d,{**v,'H':100})), (123,800))

    def test_folga_medida_comparada_sem_tolerancia(self):
        c = mesa_larga(fundo_livre=None, bf_nervura=110, largura_mh_real=119, emh=50)
        for w in (118.999999999, nextafter(119.,-inf)):
            with self.assertRaisesRegex(ValueError, 'menor folga'):
                verifica(replace(c, largura_mh_real=w))
            menor = min(folgas_pino(w, 19))
            r = verifica(replace(c, largura_mh_real=w, emh=menor))
            self.assertEqual((r['rp'],r['rp_max']),(.60,.60))
            self.assertLessEqual(r['q'], r['q_max'])
        for w in (119, nextafter(119.,inf)):
            r = verifica(replace(c, largura_mh_real=w))
            self.assertEqual((r['rp'],r['rp_max']),(.75,.75))
        r = verifica(replace(c, emh=nextafter(50.,-inf)))
        self.assertEqual((r['rp'],r['rp_max']),(.60,.75))
        with self.assertRaisesRegex(ValueError,'menor folga'):
            verifica(replace(c, emh=nextafter(50.,inf)))
        # Média exata de cotas decimais, sem depender da soma em ponto flutuante.
        bf, largura = largura_trapezio(102.3,135.7)
        r = verifica(replace(c, fundo_livre=102.3, topo_livre=135.7, bf_nervura=bf,
                             largura_mh_real=largura))
        self.assertEqual((r['rp'],r['rp_max'],r['emh_max']),(.75,.75,50))

    def test_tela_de_perfil_soldado_e_json(self):
        with patch('streamlit.download_button',wraps=st.download_button) as baixar:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),
                                    default_timeout=45).run()
            def campo(label, tipo='number_input'):
                return next(w for w in getattr(app,tipo) if w.label.startswith(label))
            campo('Perfil de aço','selectbox').select('Entrada manual')
            campo('Pinos por estação','selectbox').select(2).run()
            for rotulo, valor in [('Altura d (mm)',900), ('Largura da mesa inferior',1000),
                                   ('Largura da mesa superior',1000), ('Espessura da mesa inferior',60),
                                   ('Espessura da mesa superior',60), ('Espessura da alma',16),
                                   ('Altura total da laje',110), ('Espaçamento transversal',900)]:
                campo(rotulo).set_value(float(valor))
            app.run()
            self.assertFalse(app.exception)
            self.assertIn('L.4.3.3', campo('Espaçamento transversal').help)
            self.assertTrue(any('Entre eixos transversais' in x.value and '880,0 mm' in x.value
                                for x in app.markdown))
            self.assertTrue(any('Reduza o espaçamento transversal' in x.value for x in app.warning))
            dados = json.loads(next(call.args[1] for call in reversed(baixar.call_args_list)
                                    if call.args[0]=='Exportar caso em JSON'))
            check = next(t for t in dados['verificações'] if t['Verificação']=='Espaçamento transversal máximo')
            self.assertEqual((check['Resultado'],check['Resistente ou disponível']),('Não atende','880,00'))
