"""Regressão do diagnóstico de duplicatas. A cobertura continua bloqueada."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from interacao import MODELO_CORTE, MODELO_CRITICAS, ler_lote, leituras_lote
from cortantes import cortes_lote

X = "X;0;4000;8000;90;999"
Y = "Y;0;4000;8000;110;120"
class Duplicatas(unittest.TestCase):
    def test_identicas_nao_apagam_falhas(self):
        texto=MODELO_CORTE+'\n'.join([Y,X,X])
        with self.assertRaisesRegex(ValueError,"duplicadas"):
            ler_lote(texto,8000)
        erros=[]
        r,v,b=ler_lote(texto,8000,pendencias=erros)
        self.assertTrue(erros)
        self.assertEqual([linha[0] for linha in r],["Y","X"])
        self.assertEqual(v,{'X':999.,'Y':120.})
        itens,checks,_=cortes_lote(r,v,b,[],204.545)
        self.assertTrue(itens[1]['excede_vrd'])
        self.assertEqual(checks[0][1],999.)

    def test_picos_conflitantes_nao_associam_secoes_erradas(self):
        for par in ([X,'X;200;4000;8100;140;160'],['X;200;4000;8100;140;160',X]):
            erros=[]
            r,v,b=ler_lote(MODELO_CORTE+'\n'.join([*par,Y]),8500,pendencias=erros)
            self.assertEqual(len(r),3)
            self.assertEqual(v['X'],999.)
            pts=leituras_lote(r,MODELO_CRITICAS+'X;4000;500;25\nY;4000;500;25',pendencias=erros)
            self.assertEqual([t['combinacao'] for t in pts],['Y'])
            self.assertTrue(any('pico tem regiões conflitantes' in msg for msg in erros))

    def test_falhas_na_tela_e_no_json(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=60).run()
        linha='X;0;3250;6500;450;999'
        with patch("streamlit.download_button",return_value=False) as baixar:
            next(w for w in app.text_area if w.label.startswith('Regiões positivas')).set_value(
                MODELO_CORTE+linha+'\n'+linha).run()
        self.assertFalse(app.exception)
        j=json.loads(next(c.args[1] for c in baixar.call_args_list if c.args[0]=='Exportar caso em JSON'))
        self.assertEqual(j['situacao'],'REPROVADO')
        self.assertFalse(j['cobertura_interacao_elu'])
        self.assertIn('duplicadas',' '.join(j['pendente']))
        self.assertEqual(len(j['interacao_lote']),2)
        erros=' '.join(v['Verificação'] for v in j['verificações'] if v['Resultado']=='Não atende')
        for criterio in ('Cortante do lote • X','Momento positivo • X'):
            self.assertIn(criterio,erros)

    def test_resistencia_fora_do_dominio_nao_oculta_falha_independente(self):
        from calculo import Caso, Perfil
        from interacao import verificar_lote, verificar_secoes_lote
        c = Caso(Perfil.soldado(250,240,120,12,9,5),10000,250,30,30000,50,115,
                 1000,1000,140,False,19,420,95,105,10,2,60.5,305,100,80,False,
                 None,90,60,5000,False,exige_completa=True,fundo_livre=120,
                 topo_livre=160,largura_mh_real=140,passo_nervuras=305)
        h,l = ("H",0,5000,10000,350),("L",0,30,10000,1)
        for r in ([h,l],[l,h]):
            with self.assertRaises(ValueError):
                verificar_lote(c,r)
            erros = []
            resultados = verificar_lote(c,r,pendencias=erros)
            self.assertEqual(len(resultados),2)
            self.assertTrue(erros[0].startswith("L,"))
            for t in resultados:
                self.assertEqual(t["combinacao"],"H")
                self.assertAlmostEqual(t["mrd_kNm"],307.901584,5)
                self.assertGreater(t["msd_kNm"],t["mrd_kNm"])
            pts=leituras_lote(r,MODELO_CRITICAS+"L;30;10;0,5\nH;5000;2000;150")
            sec=verificar_secoes_lote(c,r,pts,85.,pendencias=erros)
            self.assertEqual([s['combinacao'] for s in sec],['H'])
            self.assertEqual(len(erros),2)
