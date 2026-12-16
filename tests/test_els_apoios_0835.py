"""Tensões nos apoios independentes da verificação de estabilidade."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from calculo import Perfil, Caso, verifica
from fechamento import conferir_els_apoios
from interface_fases import FIXA, MISTA


class ApoiosELS(TestCase):
    def test_dois_apoios_e_conectores_insuficientes(self):
        p = Perfil.soldado(450,200,200,14,14,9)
        c = Caso(p,9600,345,30,30000,50,130,1500,1500,130,True,19,450,105,110,20,
                 1,0,100,50,0,True,None,85,180,4800,False,2000,7600,False,True)
        r = verifica(c)
        mista = dict(area=800,fys=500,cobr_eixo=35,mcr=None)
        ap = {"esquerdo":dict(mista=mista),"direito":dict(aco=None)}
        ms = dict.fromkeys(ap,(-240.,-300.))
        checks, t, erros = conferir_els_apoios(c,r,ap,ms)
        self.assertEqual(erros,[])
        self.assertEqual(len(checks),5)
        self.assertAlmostEqual(t[0]['inferior'],-355.1103,3)
        self.assertIsNone(t[1]['armadura'])
        for dados in (None,dict(r,posicoes=[100.])):
            checks, t, erros = conferir_els_apoios(c,dados,ap,ms)
            self.assertEqual([x['lado'] for x in t],['direito'])
            self.assertIn("esquerdo",erros[0])
        mista['area'] = None
        checks, t, erros = conferir_els_apoios(c,r,ap,ms)
        self.assertEqual(len(checks),2)
        self.assertIn("armadura",erros[0])

    def test_reprovacao_com_e_sem_mcr(self):
        a = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=60)
        def rodar():
            with patch("streamlit.download_button",return_value=False) as d:
                a.run()
                self.assertFalse(a.exception)
                return json.loads(next(x.args[1] for x in d.call_args_list if x.args[0]=="Exportar caso em JSON"))
        rodar()
        a.selectbox("vm/0/Vínculos da viga na fase final").select(FIXA)
        next(x for x in a.selectbox if x.label.startswith('Pinos por estação')).select(2)
        next(x for x in a.number_input if x.label.startswith('Vão da viga')).set_value(10800.)
        rodar()
        for n,v in {"positivo/kN·m":90.,"vsd":170.,"zero_e":2000.,"zero_d":10800.,
                    "xmax":6400.,"esquerdo/msd/kN·m":100.,"direito/msd/kN·m":0.}.items():
            a.number_input("vm/0/final/"+n).set_value(v)
        a.checkbox('vm/0/final/servico').check()
        rodar()
        base = "vm/0/final/esquerdo/"
        a.selectbox(base+"sec").select(MISTA)
        rodar()
        a.number_input(base+"as").set_value(800.)
        a.number_input(base+"c").set_value(30.)
        for x in a.number_input:
            if 'ELS pré-cura no apoio esquerdo' in x.label:
                x.set_value(-60.)
            if 'ELS pós-cura no apoio esquerdo' in x.label:
                x.set_value(-260.)
        for mcr, v in ((None,170.),(1550.,170.),(None,None)):
            a.number_input(base+'mcr_dist/kN·m').set_value(mcr)
            a.number_input("vm/0/final/vsd").set_value(v)
            j = rodar()
            self.assertEqual(j["situacao"],"REPROVADO")
            self.assertAlmostEqual(j["tensoes_els_apoios"][0]['inferior'],-499.90731,4)
            self.assertTrue(any("Tensão de serviço" in t.value for t in a.error))
