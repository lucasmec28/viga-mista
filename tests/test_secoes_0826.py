"""Regressões de leituras repetidas no caso principal e no lote."""
from itertools import permutations
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from interacao import MODELO_CRITICAS, leituras_lote, separar_secoes


class SecoesIndependentes(unittest.TestCase):
    def test_conflito_no_pico_preserva_outras_secoes(self):
        for par in ((3250,180),(3250,1)):
            for linhas in permutations([(600,170),(3250,180),par]):
                erros=[]
                res, coincide = separar_secoes(linhas,3250,180,pendencias=erros)
                self.assertEqual(res,[(600,170)])
                self.assertEqual(coincide,par[1]==180)
                self.assertTrue(erros)
                with self.assertRaises(ValueError):
                    separar_secoes(linhas,3250,180)

    def test_conflitos_independem_da_ordem_no_lote_e_no_caso(self):
        for m in (120,80):
            for linhas in permutations([(600,170),(2000,120),(2000,m)]):
                erros=[]
                res,_=separar_secoes(linhas,3250,180,pendencias=erros)
                self.assertTrue(erros)
                esperados = [(600,170)] + ([(2000,120)] if m==120 else [])
                self.assertEqual(sorted(res),esperados)
                erros=[]
                csv=MODELO_CRITICAS+'\n'.join(f'A;3250;{x};{v}' for x,v in linhas)
                res=leituras_lote([('A',0,3250,6500,180)],csv,pendencias=erros)
                self.assertTrue(erros)
                self.assertEqual(sorted((s['secao_mm'],s['msd_kNm']) for s in res),esperados)

    def test_pico_duplicado_preserva_reprovacao_em_600(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60).run()
        def campo(grupo,nome):
            return next(w for w in getattr(app,grupo) if w.label.startswith(nome))
        campo('checkbox','Há cargas concentradas').check().run()
        campo('number_input','Número de seções críticas').set_value(3).run()
        campo('selectbox','Perfil de aço').select('W 250 × 28,4')
        campo('selectbox','Pinos por estação').select(2)
        campo('number_input','Momento positivo máximo').set_value(180.)
        campo('number_input','Cortante máximo de cálculo').set_value(285.)
        for i,(x,m) in enumerate([(600.,170.),(3250.,180.),(3250.,180.)],1):
            campo('number_input',f'Seção {i} • x').set_value(x)
            campo('number_input',f'Seção {i} • momento').set_value(m)
        with patch("streamlit.download_button",return_value=False) as baixar:
            app.run()
        self.assertFalse(app.exception)
        j=json.loads(next(c.args[1] for c in baixar.call_args_list if c.args[0]=='Exportar caso em JSON'))
        self.assertIn('repetida',' '.join(j['pendente']))
        self.assertEqual(j['situacao'],'REPROVADO')
        self.assertEqual(j['seções_críticas'],[[600,170]])
        linha=next(row for row in app.dataframe[0].value.itertuples(index=False,name=None)
                   if 'Conectores até x = 600 mm' in row[0])
        self.assertEqual(linha[1:3],('19,00','4,00'))
