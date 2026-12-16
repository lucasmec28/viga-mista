"""Inclusão das igualdades nas curvas de flambagem e vizinhos representáveis."""
from dataclasses import replace
from math import inf, nextafter, sqrt
from unittest import TestCase

from calculo import Perfil, verifica
from fases import (CRITICO, DIST_MCR, DIST_SIMPL, cdist_l1, limites_locais,
                   negativo_misto, resistencia_aco)
from test_calculo import referencia


NOME = "Entrada manual"


def vizinhos(x):
    return nextafter(x, -inf), x, nextafter(x, inf)


def apoio(p, fy, area, metodo, **opcoes):
    c = replace(referencia(), perfil=p, fy=fy, altura_laje=130, hf=50, nulo_esq=1500)
    return negativo_misto(c, verifica(c), NOME, "esquerdo", area, 500, 30, metodo, **opcoes)


class Fronteiras(TestCase):
    def test_flt_dois_limites(self):
        # Mpl = 173,46. Em 88,500 kN·m, λ² = 49/25 exatamente.
        p = Perfil.soldado(250,120,120,15,15,6)
        for limite, mc in ((.4,1084.125),(1.4,88.5)):
            for mcr in vizinhos(mc):
                with self.subTest(limite=limite, mcr=mcr):
                    r = resistencia_aco(p, NOME, 350, CRITICO, mcr=mcr)
                    self.assertEqual(r["lam"] == limite, mcr == mc)
                    self.assertEqual(r["lam"] <= limite, mcr >= mc)
                    if limite == 1.4:
                        chi = .51 if mcr >= mc else 1/1.4**2
                        self.assertAlmostEqual(r["mrd"], chi*173.46/1.1)
                        self.assertEqual(r["mrd"] >= 80.440, mcr < mc)

    def test_distorcao_mcr(self):
        # MRk = 151,371 kN·m. A curva de 5.3.3 inclui a igualdade em 1,5.
        p = Perfil.soldado(250,120,120,12,12,6)
        for limite, mc in ((.4,946.06875),(1.5,67.276)):
            for mcr in vizinhos(mc):
                with self.subTest(limite=limite,mcr=mcr):
                    r = apoio(p,250,510,DIST_MCR,mcr=mcr)
                    self.assertAlmostEqual(r["mcar"],151.371)
                    self.assertEqual(r["lam"] == limite, mcr == mc)
                    self.assertEqual(r["lam"] <= limite, mcr >= mc)
                    if limite == .4:
                        chi = 1 if mcr >= mc else .658**.16
                    else:
                        chi = .658**2.25 if mcr >= mc else .877/2.25
                    self.assertAlmostEqual(r["chi"],chi)

    def test_distorcao_simplificada(self):
        # Tabela L.1 com extremos iguais e Ψ = 43/56. λ⁴ = 16/625.
        x = 5000*(1-sqrt(13/56))
        valor = cdist_l1(10000,x,5000,10000-x,120.9,399.9,399.9)["cdist"]
        self.assertEqual(valor,1.66)
        p = Perfil.soldado(342,166,166,10,10,20)
        for cd in vizinhos(valor):
            with self.subTest(cdist=cd):
                r = apoio(p,400,200,DIST_SIMPL,cdist=cd)
                self.assertEqual(r["lam"] == .4, cd == valor)
                self.assertEqual(r["lam"] <= .4, cd >= valor)
                self.assertEqual(r["mrd"] >= 399.9, cd >= valor)
                self.assertAlmostEqual(r["mrd"],412.2289293693 if cd >= valor else 385.5268318153)

    def test_escala_do_diagrama_na_fronteira(self):
        p = Perfil.soldado(342,166,166,10,10,20)
        x = 5000*(1-sqrt(13/56))
        for mp, me in ((119.574,395.514), (120.9,399.9), (130,430)):
            with self.subTest(mp=mp):
                cd = cdist_l1(10000,x,5000,10000-x,mp,me,me)["cdist"]
                self.assertEqual(cd,1.66)
                self.assertEqual(apoio(p,400,200,DIST_SIMPL,cdist=cd)["lam"],.4)

    def test_razao_espessuras(self):
        for t in vizinhos(19.6):
            with self.subTest(tf=t):
                p = Perfil.soldado(320,160,160,t,t,5.6)
                if t <= 19.6:
                    self.assertGreater(apoio(p,345,200,DIST_SIMPL,cdist=1.5)["mrd"],0)
                else:
                    with self.assertRaisesRegex(ValueError,"tf/tw"):
                        apoio(p,345,200,DIST_SIMPL,cdist=1.5)

    def test_flm_limite_residual(self):
        # kc = 4√(9,8/500) = 0,56. λr = 19 para fy = 400 MPa.
        for b in vizinhos(380.):
            with self.subTest(bf=b):
                p = Perfil.soldado(520,b,b,10,10,9.8)
                r = limites_locais(p,NOME,400)
                w = p.inercia/260
                sigma = .7*400 if b <= 380 else .9*200000*.56/19**2
                self.assertAlmostEqual(r["mrd_flm"],sigma*w/1.1e6)
