"""Zeros internos separam regiões mesmo quando o momento não muda de sinal."""
import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import secao_critica, verifica
from cortantes import cortes_lote
from equilibrio import conferir_equilibrio
from interacao import (MODELO_CORTE, MODELO_CRITICAS, criticas_lote, leituras_lote,
                       ler_lote, verificar_secoes_lote)
from test_interacao_elu import principal


CASO = replace(principal(), largura_por_vao=True, nulo_esq=0., nulo_dir=None,
               x_max=3250., msd=150., vsd=100.)
LOTE = MODELO_CORTE+"L1;0;3250;6500;150;100"
SECOES = MODELO_CRITICAS+"L1;3250;750;75\nL1;3250;1500;0\nL1;3250;3250;150"
SEPARADO = MODELO_CORTE+"L1;0;750;1500;75;100\nL1;1500;3250;6500;150;100"


class Zeros(unittest.TestCase):
    def test_momento_nulo_e_cortante(self):
        c = replace(CASO, msd=0., vsd=90.)
        eq = conferir_equilibrio(c)
        self.assertTrue(eq["bloqueia"])
        self.assertFalse(eq["exige_justificativa"])
        self.assertIn("dM/dx = V", eq["mensagem"])
        for caso in (replace(c, vsd=0.), replace(c, nulo_esq=200.),
                     replace(c, largura_por_vao=False), replace(c, msd=.001)):
            self.assertFalse(conferir_equilibrio(caso)["mensagem"])

    def test_zero_interno_nao_admite_excecao(self):
        for x in (1500., 5000.):
            eq = conferir_equilibrio(CASO, criticas=[(x,0.)])
            self.assertTrue(eq["bloqueia"])
            self.assertFalse(eq["exige_justificativa"])
            self.assertIn("p. 205 e L.4.3",eq["mensagem"])
            with self.assertRaisesRegex(ValueError, "zeros adjacentes"):
                secao_critica(CASO, verifica(CASO), x, 0., 80.)
            self.assertFalse(conferir_equilibrio(CASO, criticas=[(x,.001)])["bloqueia"])

    def test_uma_regiao_e_duas_regioes(self):
        regioes, v, b = ler_lote(LOTE,6500.)
        with self.assertRaisesRegex(ValueError,"M = 0"):
            criticas_lote(CASO, regioes, SECOES, 80.)
        erros = []
        pontos = leituras_lote(regioes,SECOES,pendencias=erros)
        self.assertEqual(len(erros),1)
        self.assertIn("Linha 3 • L1",erros[0])
        self.assertEqual([p["msd_kNm"] for p in pontos],[75,0])
        self.assertEqual(cortes_lote(regioes,v,b,pontos,400.)[0][0]["comparado_kN"],100.)
        regioes, v, b = ler_lote(SEPARADO,6500.)
        self.assertEqual(leituras_lote(regioes,MODELO_CRITICAS+"L1;750;750;75\nL1;3250;3250;150"),[])

    def test_linha_ruim_nao_apaga_corte_ou_secao(self):
        reg,v,b = ler_lote(LOTE,6500.)
        erros = []
        csv = SECOES+'\nL1;3250;1000;erro\nL1;3250;3100;75\n"aspas'
        pts = leituras_lote(reg,csv,pendencias=erros)
        self.assertEqual(len(erros),3)
        self.assertEqual(cortes_lote(reg,v,b,pts,400.)[1][0][1],500.)
        validas = verificar_secoes_lote(CASO, reg, pts, 20.)
        self.assertEqual([p["secao_mm"] for p in validas],[750,3100])
        self.assertGreater(validas[0]["requeridos"],validas[0]["disponiveis"])
        erros = []
        pts = leituras_lote(reg,MODELO_CRITICAS+"erro\n"*3000+"L1;3250;750;75",pendencias=erros)
        self.assertTrue(erros)
        self.assertEqual(pts,[])


class Tela(unittest.TestCase):
    def rodar(self,*campos):
        for prefixo,valor in campos:
            next(w for w in self.t if w.type in ("checkbox","number_input","text_area")
                 and w.label.startswith(prefixo)).set_value(valor)
        self.baixar.reset_mock()
        self.t.run()
        self.assertFalse(self.t.exception)
        return json.loads(next(b.args[1] for b in self.baixar.call_args_list if b.args[0]=="Exportar caso em JSON"))

    def test_pendencia_e_reprovacao(self):
        self.baixar = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.t = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=45)
        self.rodar()
        self.rodar(("Há cargas concentradas",True),("Regiões positivas",LOTE))
        d = self.rodar(("Seções críticas do lote",SECOES),("Seção 1 • momento",0.))
        self.assertTrue(d["equilibrio_elu"]["bloqueia"])
        self.assertFalse(d["cobertura_interacao_elu"])
        for chave in ("interacao_lote","interacao_trechos"):
            self.assertEqual([t.get("revisar_zeros") for t in d[chave]], [True, True])
        self.assertEqual(sum("p. 205" in x for x in d["pendente"]),2)
        self.assertNotEqual(d["situacao"],"ATENDE")
        self.t.file_uploader[0].upload("zero.json",json.dumps(d).encode(),"application/json")
        self.rodar()
        next(b for b in self.t.button if b.label=="Importar caso").click()
        self.assertEqual(self.rodar()["pendente"],d["pendente"])
        d = self.rodar(("Seções críticas do lote",SECOES+"\nL1;3250;3000;erro\nL1;3250;3100;75"))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual(d["cortantes_lote"][0]["comparado_kN"],500.)
        d = self.rodar(("Há cargas concentradas",False),("Momento positivo máximo",0.))
        self.assertIn("dM/dx = V"," ".join(d["pendente"]))
        self.assertTrue(d["equilibrio_elu"]["bloqueia"])
