"""Extremos geométricos das barras de apoio e consistência de dados do núcleo."""
import unittest
from dataclasses import replace
from calculo import verifica
from fases import secao_fissurada
from test_interacao_elu import principal


class Geometria(unittest.TestCase):
    def test_centroide_com_largura_limitada_e_duas_faces(self):
        c=replace(principal(),largura_esq=200.,largura_dir=200.)
        for eixo in (1,59):
            for area in (800.,2200.):
                with self.assertRaisesRegex(ValueError,'800,000 mm²'):
                    secao_fissurada(c,area,eixo)
        self.assertGreater(secao_fissurada(c,2200.,25.)['ineg'],c.perfil.inercia)

    def test_nao_finitos_nem_grupo_fracionario(self):
        for nome in ('msd','vsd','emh','largura_dir','largura_esq'):
            for valor in (float('nan'),float('inf')):
                with self.assertRaises(ValueError):
                    verifica(replace(principal(),**{nome:valor}))
        for n in (1.2,2.0,True):
            with self.assertRaises(ValueError):
                verifica(replace(principal(),pinos_linha=n))
