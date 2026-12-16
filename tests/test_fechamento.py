import unittest
from dataclasses import replace
from pathlib import Path
import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

from calculo import verifica
from test_interacao_elu import principal
from interacao import MODELO, MODELO_CRITICAS, ler_regioes, verificar_lote, criticas_lote
from fechamento import (MODO, COMPLETA, ESTUDO, posicoes_reais, tensoes_elasticas_positivas,
                         tensoes_elasticas_apoio, verificacoes_laco)

class Fechamento(unittest.TestCase):
    def test_biapoiada_lote_nao_aprova_falso_positivo(self):
        c=principal()
        dados=[("A",c.nulo_esq,c.x_max,c.fim_positivo,c.msd)]
        ant,_=verificar_lote(c,dados)
        corr,_=verificar_lote(replace(c,largura_por_vao=True),dados)
        self.assertEqual(ant["n"],corr["n"])
        self.assertTrue(ant["atende"])
        self.assertFalse(corr["atende"])
        self.assertEqual(corr["b_efetiva_mm"],1625)
        self.assertAlmostEqual(corr["eta"],.18474270645)
        self.assertEqual(corr["minimo_pinos"],7)

    def test_completa_exige_100_por_lado_e_mantem_minimo_normativo(self):
        c=replace(principal(),exige_completa=True)
        r=verifica(c)
        self.assertAlmostEqual(r["eta_min"],.28)
        self.assertEqual(r["eta_requerida"],1)
        self.assertEqual(r["interacao_trechos"][0]["minimo_pinos"],13)
        self.assertFalse(r["interacao_trechos"][0]["atende"])
        c=replace(c,passo=78,primeira=25)
        r=verifica(c)
        self.assertTrue(all(t["atende"] for t in r["interacao_trechos"]))
        self.assertEqual(r["eta"],1)
        a,b=tensoes_elasticas_positivas(c,r,(20,0,0))
        self.assertAlmostEqual(a,20e6*c.perfil.yc/c.perfil.inercia)
        self.assertAlmostEqual(b,-a)

    def test_malha_real_e_espacamento_real(self):
        c=principal()
        r=verifica(c)
        ps=tuple(x for x in r["posicoes"] if x!=1350)
        rr=verifica(replace(c,estacoes_reais=ps))
        self.assertEqual(rr["ne"],r["ne"]-1)
        self.assertTrue(all(t[1]<t[2] for t in rr["checks"] if t[0]=="Espaçamento longitudinal máximo"))
        af=verifica(replace(c,estacoes_reais=(100,1350,1600,1850,2100,2210,6200)))
        c_max=next(x for x in af["checks"] if x[0]=="Espaçamento longitudinal máximo")
        self.assertGreater(c_max[1],c_max[2])
        self.assertEqual(posicoes_reais("100; 250,5\n 365",c.vao),(100,250.5,365))
        for texto in ("100; 100","0","7000","INF"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                posicoes_reais(texto,c.vao)

    def test_secoes_criticas_ja_processadas_com_pico_certo(self):
        c=principal()
        reg=ler_regioes(MODELO+"A;1100;2166;4830;200\n",c.vao)
        r=criticas_lote(c,reg,MODELO_CRITICAS+"A;2166;1250;185\nA;2166;2166;200",100)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["requeridos"],4)
        self.assertEqual(r[0]["disponiveis"],0)
        with self.assertRaises(ValueError):
            criticas_lote(c,reg,MODELO_CRITICAS+"B;2166;1200;60",100)

    def test_tensoes_negativas_equilibrio_da_secao(self):
        c=principal()
        p=c.perfil
        h=dict(area=220.,cobr_eixo=30.,pinos=4,exigidos=2)
        r=tensoes_elasticas_apoio(c,h,0.,-80.)
        y=p.d+c.altura_laje-h["cobr_eixo"]
        k=(r["superior"]-r["inferior"])/p.d
        f_aco=p.area*(r["inferior"]+k*p.yc)
        f_rebar=h["area"]*r["armadura"]
        self.assertAlmostEqual(f_aco+f_rebar,0,places=7)
        self.assertAlmostEqual(f_aco*p.yc+k*p.inercia+f_rebar*y,80e6,places=5)
        self.assertGreater(r["armadura"],0)
        with self.assertRaises(ValueError):
            tensoes_elasticas_apoio(c,{**h,"pinos":1},0,-80)
        rr=tensoes_elasticas_apoio(c,{},10,-90)
        self.assertIsNone(rr["armadura"])
        self.assertAlmostEqual(rr["superior"],80e6*(p.d-p.yc)/p.inercia)

    def test_laco(self):
        a,b=verificacoes_laco(76.55,2,100,500,24)
        self.assertEqual(a[1],76.55)
        self.assertLess(a[2],a[1])
        self.assertGreater(b[1],b[2])

class InterfaceFechamento(unittest.TestCase):
    def test_modo_novo_completo_e_estudo_sem_aprovacao(self):
        path=Path(__file__).resolve().parents[1]/"app.py"
        with patch("streamlit.download_button",return_value=False) as down:
            a=AppTest.from_file(str(path),default_timeout=35).run()
            modo=next(x for x in a.selectbox if x.label==MODO)
            self.assertEqual(modo.value,COMPLETA)
            self.assertFalse(a.exception)
            out=json.loads([c.args[1] for c in down.call_args_list if c.args[0]=="Exportar caso em JSON"][-1])
            self.assertTrue(out["entrada_mm_MPa_kNm_kN"]["exige_completa"])
            self.assertTrue(any("referenciar modelo" in s for s in out["verificacoes_externas_pendentes"]))
            modo.select(ESTUDO).run()
            self.assertFalse(a.success)
            self.assertTrue(any("Modo Estudo" in x.value for x in a.info))

    def test_fechamento_exige_documentos_e_invalida_apos_edicao(self):
        from io import BytesIO
        from docx import Document
        path=Path(__file__).resolve().parents[1]/"app.py"
        def w(a,t,p): return next(x for x in getattr(a,t) if x.label.startswith(p))
        with patch("streamlit.delta_generator.DeltaGenerator.download_button",return_value=False) as out:
            a=AppTest.from_file(str(path),default_timeout=35).run()
            w(a,"text_input","Especificação do aço").set_value("Perfil do ensaio / R01")
            w(a,"radio","Nervuras em relação").set_value("Paralelas")
            w(a,"selectbox","A envoltória tem").select("Não")
            w(a,"selectbox","Condição construtiva").select("Escorada conforme L.1.1.2 g")
            w(a,"checkbox","Confirmei que não há").check()
            w(a,"checkbox","Inserir momentos de serviço").check()
            w(a,"checkbox","Conferir flecha (ELS)").check()
            a.run()
            w(a,"number_input","Espaçamento longitudinal").set_value(100.)
            w(a,"number_input","Pós-cura de curta").set_value(25.)
            w(a,"number_input","M de carga uniforme em todo o vão · Pós-cura de curta duração").set_value(40.)
            for k,v in (("obra/positivo/0/msd/kN·m",0.),("obra/negativo/0/msd/kN·m",0.),("obra/vsd",0.)):
                a.number_input(key="vm/0/"+k).set_value(v)
            a.run()
            w(a,"checkbox","Confirmei no modelo").check().run()
            self.assertFalse(a.success)
            for p in ("Modelo e combinações","Origem do Ec informado","Conectores, costura e ligações","Laje e verificações de serviço"):
                w(a,"text_input",p).set_value("Documento sintético / rev. 1")
            a.run()
            self.assertFalse(a.success)
            w(a,"checkbox","O responsável conferiu").check().run()
            self.assertTrue(a.success)
            self.assertFalse(a.warning)
            word=next(x.args[1] for x in reversed(out.call_args_list) if x.args[0]=="Baixar memória em Word")
            doc=Document(BytesIO(word()))
            self.assertTrue(any("Escopo das verificações" in p.text for p in doc.paragraphs))
            self.assertTrue(any("Documento sintético" in c.text for t in doc.tables for r in t.rows for c in r.cells))
            w(a,"number_input","Pós-cura de curta").set_value(26.).run()
            self.assertFalse(a.success)
            self.assertTrue(any("falta referenciar modelo" in s.value for s in a.info))
