"""Regressões da auditoria de 0.8.3. R04 e R05."""
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil, verifica
from catalogos import BITOLAS, perfil_catalogo
from fases import (CENTRO, TOPO, CENTRAL, UNIFORME, GERAL, limite_fla,
                   resistencia_aco, sensibilidade_laminado)
from interacao import verificar_lote
from memoria import conteudo
from test_calculo import referencia


APP = Path(__file__).resolve().parents[1] / "app.py"
W610 = "W 610 × 82,0"
W410 = "W 410 × 38,8"


def exemplo():
    return Caso(perfil_catalogo(W610),10000,345,30,27000,50,110,500,500,134,
                False,19,450,95,105,10,1,57.5,305,100,0,True,None,1010,404,5000,False,
                largura_por_vao=True,exige_completa=True,desvio_stud=0,fundo_livre=134,
                passo_nervuras=305)


class Perfis(unittest.TestCase):
    def test_r04_flexao_positiva_mantem_aproximacao_e_quantifica_diferenca(self):
        c = exemplo()
        r = verifica(c)
        d, = sensibilidade_laminado(c,W610,r)
        self.assertAlmostEqual(r["mrd"],1007.830962676)
        self.assertAlmostEqual(d["MRd_Zx_kNm"],1015.779895136)
        self.assertAlmostEqual(d["diferenca_percentual"],-.78254477)
        self.assertAlmostEqual(d["yp_adotado_mm"],136.23639752)
        self.assertAlmostEqual(d["yp_Zx_mm"],125.27639752)
        self.assertTrue(d["margem_sensivel"])
        self.assertLess(r["mrd"],c.msd)
        self.assertGreater(d["MRd_Zx_kNm"],c.msd)
        c = replace(c,msd=870)
        self.assertFalse(sensibilidade_laminado(c,W610,verifica(c))[0]["margem_sensivel"])
        self.assertFalse(sensibilidade_laminado(c,"Entrada manual",r))

    def test_r04_referencia_apenas_na_alma_plana(self):
        n = 0
        for nome in BITOLAS:
            c = replace(exemplo(),perfil=perfil_catalogo(nome))
            aux = sensibilidade_laminado(c,nome,verifica(c))
            if aux and aux[0]["MRd_Zx_kNm"] is not None:
                d = aux[0]
                n += 1
                self.assertLess(d["MRd_adotado_kNm"],d["MRd_Zx_kNm"])
                self.assertGreaterEqual(d["yp_Zx_mm"],(c.perfil.d-c.perfil.h_plana)/2)
        self.assertEqual(n,35)
        c = replace(exemplo(),largura_esq=810,largura_dir=810,pinos_linha=2,
                    afast_transv=80,sobre_alma=False)
        self.assertIsNone(sensibilidade_laminado(c,W610,verifica(c))[0]["MRd_Zx_kNm"])
        c = replace(c,largura_esq=870,largura_dir=870)
        self.assertFalse(sensibilidade_laminado(c,W610,verifica(c)))

    def test_r04_lote_usa_o_lado_com_menos_pinos(self):
        c = replace(exemplo(),msd=800.)
        regioes = [("Outro",0.,5000.,10000.,1080.),("Perto",0.,5000.,10000.,1010.)]
        lote = verificar_lote(c,regioes)
        principal, escolha = sensibilidade_laminado(c,W610,verifica(c),lote)
        self.assertFalse(principal["margem_sensivel"])
        self.assertEqual(escolha["combinacao"],"Perto")
        lote = verificar_lote(c,[("Parcial",0.,1050.,10000.,600.)])
        r2 = verifica(replace(c,x_max=1050.,msd=600.))
        self.assertNotEqual(lote[0]["eta"],lote[1]["eta"])
        d = sensibilidade_laminado(c,W610,verifica(c),lote[::-1])[-1]
        self.assertAlmostEqual(d["MRd_Zx_kNm"],sensibilidade_laminado(c,W610,r2)[0]["MRd_Zx_kNm"])

    def test_r05_carga_superior_exige_altura(self):
        p = perfil_catalogo(W410)
        for zg in (0,-5,None,float("nan")):
            with self.assertRaisesRegex(ValueError,"199,5 mm"):
                resistencia_aco(p,W410,345,TOPO,lb=6500,cb=1.127,c2=.454,zg=zg)
        r = resistencia_aco(p,W410,345,TOPO,lb=6500,cb=1.127,c2=.454,zg=p.d/2)
        self.assertAlmostEqual(r["mrd"],41.7149580108)
        meia_altura = resistencia_aco(p,W410,345,CENTRO,lb=6500,cb=1.127)
        self.assertAlmostEqual(meia_altura["mrd"],56.581153669)

    def test_r05_eixo_de_menor_inercia(self):
        p = Perfil.soldado(160,300,300,18,18,6)
        self.assertLess(p.inercia,p.iy_chapas)
        for avaliar in (p.validar, lambda:limite_fla(p,"Entrada manual",345),
                        lambda:resistencia_aco(p,"Entrada manual",345,CENTRO,lb=6000),
                        lambda:verifica(replace(referencia(),perfil=p))):
            with self.assertRaisesRegex(ValueError,"Ix maior que Iy"):
                avaliar()


class Interface(unittest.TestCase):
    def setUp(self):
        m = patch("memoria.conteudo",wraps=conteudo)
        self.mc = m.start()
        self.addCleanup(m.stop)
        self.a = AppTest.from_file(str(APP),default_timeout=60).run()
        self.assertFalse(self.a.exception)

    def preencher(self,valores):
        for k,v in valores.items():
            grupo = self.a.selectbox if isinstance(v,str) else self.a.number_input
            w = next(x for x in grupo if x.label.startswith(k) or x.key=="vm/0/"+k)
            w.set_value(v)
        self.a.run()
        self.assertFalse(self.a.exception)

    def test_r04_resultados_e_memoria(self):
        self.preencher({"Perfil de aço":W610,"Vão da viga":10000.,
                        "Eixo a eixo até a viga • esquerdo":1000.,"Eixo a eixo até a viga • direito":1000.,
                        "Momento positivo máximo":1010.})
        self.assertTrue(any("A diferença alcança" in v.value for v in self.a.warning))
        args = self.mc.call_args.args
        self.assertAlmostEqual(args[3]["sensibilidade_laminado"][0]["MRd_Zx_kNm"],1015.779895136)
        for nivel in ("Simplificada","Detalhada","Completa"):
            blocos = conteudo(*args[:-1],nivel)
            self.assertTrue(any(t=="p" and "1.007,83" in v and "1.015,78" in v for t,v in blocos))

    def test_r05_sinal_altura_e_eixo_na_tela(self):
        pos, neg = "obra/positivo/0/", "obra/negativo/0/"
        self.preencher({"Perfil de aço":W410,pos+"msd/kN·m":50.,neg+"msd/kN·m":35.,"obra/vsd":31.})
        self.preencher({pos+"estabilidade":TOPO,neg+"estabilidade":TOPO})
        for padrao in (UNIFORME,CENTRAL):
            self.preencher({pos+"diagrama":padrao,neg+"diagrama":padrao,
                            pos+"lb":6500.,neg+"lb":6500.,pos+"zg":0.,neg+"zg":199.5})
            pend = self.mc.call_args.args[3]["pendente"]
            self.assertTrue(any("zg maior que zero" in v for v in pend))
            self.assertTrue(any("incompatível com momento negativo" in v for v in pend))
            self.assertFalse(any("Construção • momento" in v[0] for v in self.mc.call_args.args[2]))
        self.preencher({neg+"diagrama":GERAL,pos+"diagrama":UNIFORME,pos+"zg":199.5})
        self.preencher({neg+"c1":1.45,neg+"c2":.4})
        self.assertFalse(any("incompatível com momento negativo" in v for v in self.mc.call_args.args[3]["pendente"]))
        self.assertTrue(any("Construção • momento positivo" in v[0] and v[1]>v[2] for v in self.mc.call_args.args[2]))
        self.preencher({"Perfil de aço":"Entrada manual"})
        self.preencher({"Altura d (mm)":160.,"Largura da mesa inferior":300.,"Largura da mesa superior":300.,
                        "Espessura da mesa inferior":18.,"Espessura da mesa superior":18.,"Espessura da alma":6.})
        self.assertTrue(any("Ix maior que Iy" in v.value for v in self.a.error))
        self.assertFalse(self.a.metric)
