"""5.4.2.3 a. Um limite necessário não é o fator real do diagrama."""
from dataclasses import replace
from math import sqrt
from unittest import TestCase

from calculo import Perfil, verifica
from equilibrio import limite_cb_parcial
from equacoes import desenvolvimento
from fases import CENTRO, TOPO, resistencia_aco
from interface_fases import resultados_apoio
from test_contencoes_089 import BASE

P = Perfil.soldado(400,180,180,12,12,8)
LADOS = ("esquerdo","direito")
CASO = replace(BASE,perfil=P,vao=8000,x_max=4000,msd=220,vsd=220,
               nulo_esq=4000-sqrt(8)*1000,nulo_dir=4000+sqrt(8)*1000)


def apoios(cb, lb=8000):
    return {lado:dict(titulo="Momento negativo • apoio "+lado,msd=220,
                      aco=resistencia_aco(P,"Soldado",345,CENTRO,lb=lb,cb=cb)) for lado in LADOS}


class LimiteCb(TestCase):
    def test_mb_no_pico_impede_aceite_com_cb_impossivel(self):
        a=apoios(3.)
        r=verifica(CASO)
        for lado in LADOS:
            checks,d=resultados_apoio(CASO,r,'Soldado',lado,a[lado],a)
            self.assertLess(d["mrd"],220.)
            self.assertAlmostEqual(d["mrd"],101.270,3)
            self.assertEqual(d["cb"],1.)
            self.assertEqual(a[lado]["aco"]["cb"],3.)
            self.assertEqual(d["limite_cb"]["teto"],12.5/6.5)
            self.assertIn('MB',d["origem_cb"])
            self.assertIn('região positiva',d['escopo_misto'])
            eq = {v.nome:v.resultado for k,v in desenvolvimento(
                CASO,r,r["checks"],{"resistências_por_trecho":[d]}) if k=="eq"}
            self.assertAlmostEqual(eq["C_b_teto"],12.5/6.5)
            self.assertEqual(eq["C_b"],1.)
            self.assertAlmostEqual(eq["M_cr"],d["mcr"])

    def test_outra_secao_cria_limite_sem_presumir_parabola(self):
        a=apoios(1.8)
        for lado in LADOS:
            _,d=resultados_apoio(CASO,{},'Soldado',lado,a[lado],a)
            self.assertNotIn('limite_cb',d)
            self.assertEqual(d['cb'],1.8)
            _,d=resultados_apoio(CASO,{},'Soldado',lado,a[lado],a,leituras=[(2000.,110.)])
            self.assertAlmostEqual(d["limite_cb"]["teto"],12.5/8)
            self.assertEqual(d['cb'],1.)

    def test_teto_por_cortante_fora_do_pico_nao_se_aplica_ao_c1(self):
        a=apoios(3.,900.)
        for lado in LADOS:
            _,d=resultados_apoio(CASO,{},'Soldado',lado,a[lado],a)
            self.assertNotIn('escopo_misto',d)
            # Fora do pico, |M| em cada quarto ainda tem um mínimo imposto por |V|.
            self.assertAlmostEqual(d["limite_cb"]["teto"],12.5/(2.5+10*.55))
            self.assertEqual(d["cb"],1.)
            self.assertIsNone(limite_cb_parcial(lado,dict(metodo=TOPO,lb=8000,cb=3.),a,8000,1000,4000,7000,220))
