"""Limites da linha neutra, cotas referidas aos apoios e cortante de obra."""
from dataclasses import replace
from math import inf, nextafter
import unittest
from unittest.mock import patch
from calculo import Caso, Perfil, verifica
from cortantes import corte_principal, MINIMO_OBRA
from equilibrio import conferir_equilibrio
from fases import TRACIONADA, CENTRAL, UNIFORME
from fechamento import situacao
from intervalos import limites_internos
from interface_fases import concretagem
from test_corte_obra_0810 import Form


def caso():
    p = Perfil.soldado(400,190,190,14,14,6)
    return Caso(p,8000,345,30,27000,50,130,1500,1500,150,True,19,450,100,105,20,2,0,100,50,80,
                False,None,100,80,4000,False,837.722,7162.278)


class Precisao(unittest.TestCase):
    def test_linha_neutra_na_face_da_mesa_inferior(self):
        c = replace(caso(), vao=6000,fy=275,fck=28,ec=30000,altura_laje=110,
                    largura_esq=250,largura_dir=250,pinos_linha=1,afast_transv=0,sobre_alma=True,
                    passo=200,primeira=100,x_max=3000,largura_por_vao=True,
                    nulo_esq=0,nulo_dir=6000,exige_completa=True)
        def calcular(bi):
            return verifica(replace(c,perfil=Perfil.soldado(285.4,bi,180,20,15,5.5)))
        for bi in (nextafter(305.86,0.),305.86):
            r = calcular(bi)
            self.assertEqual(r["fhd"],510.)
            # Momento em torno da face superior da mesa inferior.
            m = 250*(20*bi*10+250.4*5.5*125.2+180*15*(250.4+7.5))+510000*(265.4+80)
            self.assertAlmostEqual(r["mrd"],m/1e6,10)
        with self.assertRaisesRegex(ValueError,"mesa inferior"):
            calcular(nextafter(305.86,inf))

    def test_leituras_opostas_da_mesma_contencao(self):
        c = caso()
        for lado in ("esquerdo","direito"):
            outro = "direito" if lado=="esquerdo" else "esquerdo"
            for m2 in (93.6016,93.60161,93.602):
                apoios = {k:dict(msd=60,aco=dict(metodo=TRACIONADA,lb=lb,m2=m,
                            mcl=round(100-160*(lb/8000-1)**2,5)))
                          for k,lb,m in ((lado,3200.1,93.6016),(outro,4799.9,m2))}
                self.assertIsNone(limites_internos(8000,c.nulo_esq,c.nulo_dir,apoios))
                eq = conferir_equilibrio(c,apoios)
                self.assertAlmostEqual(eq["v_min_kN"],60/.837722)
                self.assertFalse(corte_principal(eq,445.8266))
                self.assertTrue(all(t["fim_mm"]-t["inicio_mm"]>1 for t in eq["trechos"]))
            apoios[outro]["aco"]["m2"] = 94.
            with self.assertRaisesRegex(ValueError,"mesma contenção"):
                limites_internos(8000,c.nulo_esq,c.nulo_dir,apoios)

    def test_intervalo_real_curto_entre_duas_leituras(self):
        eq = conferir_equilibrio(caso(),{},[(3000.,70.),(3000.001,70.01)])
        self.assertGreater(eq["v_min_kN"],9999.)

    def test_cortante_conhecido_sem_zg(self):
        for padrao,lb in ((UNIFORME,2000.),(CENTRAL,1000.)):
            for v in (None,200.):
                form = Form(v,240.,padrao)
                form.valores.update({"obra/positivo/0/lb":lb,"obra/positivo/0/zg":None})
                with patch("interface_fases.st"):
                    checks,detalhes,faltas = concretagem(form,caso().perfil,"soldado",345,"kN·m",1.)
                self.assertFalse(detalhes)
                self.assertTrue(faltas)
                self.assertEqual(situacao(checks,faltas,[]),"REPROVADO")
                self.assertEqual([a for t,a,*_ in checks if t==MINIMO_OBRA],[480.])
