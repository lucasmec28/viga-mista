"""Aço isolado com dois trechos negativos no mesmo comprimento destravado."""
from dataclasses import replace
from unittest import TestCase

from calculo import Caso, Perfil
from equilibrio import conferir_equilibrio
from fases import CENTRO, TOPO, resistencia_aco
from interface_fases import resultados_apoio

NOME = "Entrada manual"
P = Perfil.soldado(300,150,150,12,12,6)
BASE = Caso(P,12000,345,30,30000,50,130,1100,1100,125,True,19,450,100,105,
            20,1,53,80,40,0,True,None,60,32,5000,True,1250,6875,False,True)


def apoio(m,lb,cb=1.,metodo=CENTRO):
    opt = dict(zg=150.,c2=.5) if metodo==TOPO else {}
    return dict(msd=m,titulo="Momento negativo • apoio",aco=resistencia_aco(
        P,NOME,345,metodo,lb=lb,cb=cb,**opt))


class Contencoes(TestCase):
    def test_secante_limite_e_espelho(self):
        for lado in ("esquerdo","direito"):
            esq = lado=="esquerdo"
            outro = "direito" if esq else "esquerdo"
            c = BASE if esq else replace(BASE,nulo_esq=5125,x_max=7000,nulo_dir=10750)
            for metodo in (CENTRO,TOPO):
                a = {lado:apoio(20,11000,metodo=metodo), outro:apoio(164,1000)}
                checks,d = resultados_apoio(c,{},NOME,lado,a[lado],a)
                self.assertAlmostEqual(checks[0][1],132.)
                self.assertEqual(d["x_extremo_mm"],11000 if esq else 1000)
                self.assertLess(d["mrd"],132.)
                self.assertIn("secante",d["origem_extremo"])
                self.assertEqual(a[lado]["msd"],20.)
                if metodo==CENTRO:
                    self.assertAlmostEqual(d["mrd"],39.48495,5)

    def test_leitura_obrigatoria_e_conferencia_por_cortante(self):
        c = replace(BASE,vsd=40)
        a = {"esquerdo":apoio(20,11000), "direito":apoio(164,1000)}
        def verificar():
            return resultados_apoio(c,{},NOME,"esquerdo",a["esquerdo"],a)
        with self.assertRaisesRegex(ValueError,"outra contenção"):
            verificar()
        e = a["esquerdo"]["aco"]
        e["m_extremo"]=130
        self.assertAlmostEqual(verificar()[0][0][1],130)
        self.assertFalse(conferir_equilibrio(c,a)["mensagem"])
        e["m_extremo"]=20
        self.assertTrue(conferir_equilibrio(c,a)["exige_justificativa"])
        e["m_extremo"]=165
        with self.assertRaisesRegex(ValueError,"supera em módulo"):
            verificar()

    def test_quartos_do_vao_diretos_sem_carga_uniforme(self):
        c = replace(BASE,vao=10000,nulo_esq=2500,nulo_dir=7500,msd=100,vsd=40)
        for fator in (1.,2.5):
            a = {lado:apoio(100,10000,fator) for lado in ("esquerdo","direito")}
            for lado in a:
                checks,d = resultados_apoio(c,{},NOME,lado,a[lado],a)
                self.assertAlmostEqual(d["cb"],min(fator,12.5/6.5))
                self.assertIn("zeros e pico",d["origem_cb"])
                self.assertNotIn("carga uniforme",d["origem_cb"])
                self.assertGreater(checks[0][1],checks[0][2])
                if fator>1:
                    self.assertAlmostEqual(d["mrd"],84.688,3)
        _,d = resultados_apoio(replace(c,nulo_esq=2499),{},NOME,"direito",a["direito"],a)
        self.assertNotIn("controle_cb",d)
