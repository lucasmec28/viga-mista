from dataclasses import replace
from math import sqrt
import unittest

from calculo import Caso, Perfil, verifica, rigidez, E, secao_critica, costura_transversal
from catalogos import perfil_catalogo


def referencia():
    return Caso(perfil_catalogo("W 460 × 52,0"),9000,345,30,26070,75,140,1125,1125,137,
                False,19,415,125,135,10,1,59,274,250,0,True,274,311.9,160,4500,False)


class VigaMista(unittest.TestCase):
    def test_referencia_publicada(self):
        r = verifica(referencia())
        for k,v,t in [("q",70.6,.05),("mrd",607.7,.1),("vrd",643.6,.1),("eta",.541,.001)]:
            self.assertAlmostEqual(r[k],v,delta=t)
        self.assertAlmostEqual(r["curta"].ief/1e4,61992,delta=3)
        self.assertAlmostEqual(r["longa"].ief/1e4,47973,delta=3)
        self.assertEqual((r["ne"],r["nd"],r["n_integral"]),(16,16,30))

    def test_interacao_total_blocos_dentro_da_laje_e_do_aco(self):
        c = replace(referencia(),passo=100,primeira=50)
        r = verifica(c)
        self.assertEqual(r["eta"],1)
        self.assertAlmostEqual(r["mrd"],r["fhd"]*(c.perfil.d/2+c.altura_laje-r["bloco"]/2)/1000)
        c = replace(c,largura_esq=250,largura_dir=250)
        r = verifica(c)
        self.assertEqual(r["eta"],1)
        self.assertAlmostEqual(r["bloco"],65)
        self.assertGreater(r["mrd"],0)

    def test_plastificacao_alma_por_equilibrio_independente(self):
        p = Perfil(400,150,10,12,376,7360,(150*400**3-140*376**3)/12)
        c = replace(referencia(),perfil=p,largura_esq=60,largura_dir=60)
        r = verifica(c)
        fyd=c.fy/1.1
        comp=r["fhd"]*1000
        area_comp=(p.area-comp/fyd)/2
        linha=p.tf+(area_comp-p.bf*p.tf)/p.tw
        self.assertGreater(linha,p.tf)
        mom = 0
        for i in range(40000):
            y=(i+.5)*.01
            largura=p.bf if y<p.tf or y>p.d-p.tf else p.tw
            mom += (.01*largura*fyd*y)*(1 if y>=linha else -1)
        mom+=comp*(c.altura_laje-r["bloco"]/2)
        self.assertAlmostEqual(r["mrd"],mom/1e6,delta=.01)

    def test_ln_na_capa_descarta_tracao(self):
        p=referencia().perfil
        r=rigidez(p,4500,180,50,6,1)
        topo=p.d+50+180
        self.assertGreater(r.ln,p.d+50)
        self.assertAlmostEqual(p.area*(r.ln-p.d/2),4500/6*(topo-r.ln)**2/2,places=5)
        self.assertEqual(r.ief,r.itr)

    def test_pino_no_pico_fica_fora_de_ambos_os_lados(self):
        r=verifica(replace(referencia(),vao=6000,x_max=3000,passo=500,primeira=500))
        self.assertEqual((r["ne"],r["nd"],r["n_total"]),(5,5,11))

    def test_limites_geometricos(self):
        c=replace(referencia(),altura_laje=110,emh=49.9)
        r=verifica(c)
        self.assertEqual(r["rp"],.6)
        falhas = {k for k,s,d,_,_ in r["checks"] if s>d}
        self.assertIn("Capa acima da fôrma",falhas)
        self.assertIn("Cobrimento sobre a cabeça",falhas)

    def test_grupo_e_paralelo(self):
        c=replace(referencia(),pinos_linha=2,afast_transv=80)
        self.assertEqual(verifica(c)["rg"],.85)
        self.assertEqual(verifica(replace(c,paralelo=True))["rg"],1)
        with self.assertRaises(ValueError):
            verifica(replace(c,paralelo=True,bf_nervura=80))

    def test_grau_min_e_contagem_no_lado_fraco(self):
        c=replace(referencia(),passo=700,x_max=2700,msd=500)
        r=verifica(c)
        self.assertLess(r["ne"],r["nd"])
        self.assertLess(r["eta"],r["eta_min"])
        self.assertAlmostEqual(r["eta"],r["ne"]*r["q"]/r["fhd"])

    def test_secoes_criticas(self):
        c=referencia()
        r=verifica(c)
        self.assertEqual(secao_critica(c,r,1300,280,120),(14,4))
        self.assertEqual(secao_critica(c,r,8000,80,120),(0,3))
        with self.assertRaises(ValueError):
            secao_critica(c,r,1000,330,120)

    def test_costura(self):
        c=referencia()
        r=verifica(c)
        checks=costura_transversal(c,r,75,600,2400)
        self.assertAlmostEqual(checks[0][1],16*r["q"]*1000/4500)
        self.assertAlmostEqual(checks[1][1],65.0)
        self.assertLess(checks[0][2],costura_transversal(c,r,250,600,2400)[0][2])

    def test_limites_de_dominio(self):
        c=referencia()
        for mod in [dict(msd=-10),dict(primeira=9100),dict(x_max=0),dict(largura_dir=0,largura_esq=0)]:
            with self.assertRaises(ValueError):
                verifica(replace(c,**mod))
        p=Perfil(300,100,2,10,280,2560,(100*300**3-98*280**3)/12)
        with self.assertRaisesRegex(ValueError,"domínio plástico"):
            verifica(replace(c,perfil=p))
