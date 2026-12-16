"""Uma falha de leitura do CSV não deve autorizar cobertura nem apagar falhas válidas."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from interacao import MODELO_CORTE, ler_lote

A = "EL1;0;3250;6500;430;270"
B = "EL2;0;3200;6500;100;erro"
C = "EL3;0;3200;6500;100;750"


class LeituraParcial(unittest.TestCase):
    def test_estrita_e_diagnostica(self):
        for ordem in [(A,B,C),(B,A,C),(A,C,B)]:
            texto = MODELO_CORTE + "\n".join(ordem)
            with self.assertRaises(ValueError):
                ler_lote(texto,6500)
            erros = []
            regioes, cortes, _ = ler_lote(texto,6500,pendencias=erros)
            self.assertEqual(len(regioes),2)
            self.assertEqual(cortes, {"EL1":270,"EL3":750})
            self.assertEqual(len(erros),1)
            self.assertIn(f"linha {ordem.index(B)+2}",erros[0])

    def test_sem_mesclar_picos_ambiguos(self):
        for falha in (B, 'EL2;0;3200;6500;100;nan','EL2;1;2',A.replace('EL1','EL2')+'\n'+A.replace('EL1','EL2'),'"aspa sem fim'):
            erros=[]
            regioes, cortes, _ = ler_lote(MODELO_CORTE+A+'\n'+falha,6500,pendencias=erros)
            self.assertTrue(erros)
            self.assertEqual([r[0] for r in regioes],["EL1"])
            self.assertEqual(cortes,{"EL1":270})

    def test_cortantes_conflitantes_ficam_pendentes(self):
        erros=[]
        texto = MODELO_CORTE+'X;0;1000;2300;100;180\nX;2300;4100;6500;230;610'
        self.assertEqual(ler_lote(texto,6500,pendencias=erros)[1],{'X':610})
        self.assertIn("repita",erros[0])

    def test_conserva_reprovacao_e_bloqueia_confirmacao(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=60).run()
        with patch('streamlit.download_button',return_value=False) as download:
            next(x for x in app.text_area if x.label.startswith("Regiões positivas")).set_value(
                MODELO_CORTE+'\n'.join((A,B,C))).run()
        self.assertFalse(app.exception)
        dados = json.loads(next(c.args[1] for c in download.call_args_list if c.args[0]=="Exportar caso em JSON"))
        self.assertEqual(dados['situacao'],'REPROVADO')
        self.assertFalse(dados.get('cobertura_interacao_elu'))
        self.assertIn('linha 3',' '.join(dados['pendente']))
        erros = ' '.join(v['Verificação'] for v in dados['verificações'] if v['Resultado']=='Não atende')
        self.assertIn('Momento positivo • EL1', erros)
        self.assertIn('Cortante do lote • EL3', erros)
