"""A fronteira decimal bF/hF = 1,5 vale para domínio e fator de grupo."""
from dataclasses import replace
from math import nextafter
from unittest import TestCase
from calculo import Caso, Perfil, verifica
from fechamento import situacao
from catalogos import DECKS


class RazaoNervura(TestCase):
    def setUp(self):
        p=Perfil.soldado(320,170,170,14,14,8)
        self.c=Caso(p,8400,345,30,30500,40.2,130,1550,900,60.3,True,19,450,100,105,20,
                    1,0,140,70,0,False,None,320,180,4200,False,exige_completa=True,
                    passo_nervuras=210,fundo_livre=50,topo_livre=70.6)

    def test_limiar_decimal(self):
        r=verifica(self.c)
        self.assertEqual(r["rg"],1.)
        self.assertAlmostEqual(r["q"],76.552759,5)
        self.assertEqual((r["n_integral"],r["ne"],r["nd"]),(30,30,30))
        self.assertEqual(situacao(r["checks"],[],[]),"ATENDE")

    def test_lados_do_limiar_inclusive_catalogo(self):
        for hf in {40.2, *[v[0] for v in DECKS.values()]}:
            limite=60.3 if hf==40.2 else 1.5*hf
            c=replace(self.c,hf=hf,fundo_livre=None,topo_livre=None)
            for largura,rg in ((nextafter(limite,0.),.85),(limite,1.),(nextafter(limite,200.),1.)):
                caso=replace(c,bf_nervura=largura)
                self.assertEqual(verifica(caso)["rg"],rg)
                grupo=replace(caso,pinos_linha=2,afast_transv=80)
                if rg==1.:
                    self.assertEqual(verifica(grupo)["rg"],rg)
                else:
                    with self.assertRaisesRegex(ValueError,"estreita"):
                        verifica(grupo)
