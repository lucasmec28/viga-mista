"""Regressões B01, B06 e B07. Igualdades e valores vizinhos de cada limite."""
from dataclasses import replace
from math import inf, nextafter, pi
from unittest import TestCase

from calculo import (Caso, Perfil, envoltoria_costura, folgas_pino, quantidade_secao,
                     secao_critica, verifica)
from catalogos import largura_trapezio, perfil_catalogo
from fases import limite_fla, propriedades
from fechamento import calcular_laco, situacao
from interacao import MODELO, MODELO_CRITICAS, criticas_lote, ler_regioes


def viga():
    return Caso(perfil_catalogo("W 200 × 22,5"), 9760, 345, 30, 27000, 50, 110, 250, 812.5,
                107.6, False, 19, 450, 95, 105, 10, 1, 38.6, 305, 152.5, 0, True, 305,
                50, 45, 4880, False, exige_completa=True, fundo_livre=95, topo_livre=120.2,
                largura_mh_real=107.6, passo_nervuras=305, largura_por_vao=True)


class Precisao(TestCase):
    def test_b01_mesma_envoltoria_por_medida_desvio_e_abertura_real(self):
        _, largura = largura_trapezio(95, 120.2)
        self.assertEqual(folgas_pino(largura, 19, 5.7), (50, 38.6))
        for desvio in (None, 5.7):
            for topo in (120.2, None):
                c = replace(viga(), desvio_stud=desvio, topo_livre=topo)
                r = verifica(c)
                self.assertEqual((r["emh_max"], r["desvio_nervura"]), (50, 5.7))
                self.assertEqual((r["rp"], r["rp_max"], r["eta"]), (.60, .75, 1))
                q = pi*19**2/4*450/1250
                self.assertAlmostEqual(r["q"], .60*q)
                self.assertAlmostEqual(r["q_max"], .75*q)
                laco, checks = calcular_laco(r["q_max"], 2, 157.08, 500, 25, 95, 10, 50)
                self.assertAlmostEqual(laco["TSd_kN"], .75*q)
                self.assertEqual(situacao(checks, [], []), "REPROVADO")
                _, dados = envoltoria_costura(c, r, 230, 500, 2500)
                self.assertAlmostEqual(dados["q_demanda_kN"], .75*q)

    def test_b01_sem_arredondar_para_50(self):
        # A mesma folga, por deslocamento, pode chegar com resíduo no campo derivado.
        c = replace(viga(), topo_livre=None, largura_mh_real=128.2, desvio_stud=4.6,
                    emh=(128.2-19)/2-4.6)
        self.assertEqual(verifica(c)["rp"], .75)
        self.assertEqual(folgas_pino(128.2, 19, 4.6), (59.2, 50))
        self.assertEqual(verifica(replace(c, desvio_stud=None))["rp"], .60)
        for destino, rp in ((-inf, .60), (inf, .75)):
            # A folga oposta cresce com o desvio e diminui com a folga medida.
            medido = verifica(replace(viga(), emh=nextafter(38.6, -destino)))
            deslocado = verifica(replace(viga(), desvio_stud=nextafter(5.7, destino)))
            self.assertEqual((medido["rp_max"], deslocado["rp_max"]), (rp, rp))
            c = replace(viga(), topo_livre=None, largura_mh_real=130)
            self.assertEqual(verifica(replace(c, emh=nextafter(50., destino)))["rp"], rp)
            desvio = nextafter(5.5, -destino)
            emh = min(folgas_pino(130, 19, desvio))
            self.assertEqual(verifica(replace(c, emh=emh, desvio_stud=desvio))["rp"], rp)

    def test_b06_perfil_soldado_criticas_e_csv(self):
        p = Perfil.soldado(200, 135, 135, 12.8, 12.8, 10)
        c = replace(viga(), perfil=p, vao=6100, fy=250, largura_esq=2000, largura_dir=2000,
                    bf_nervura=134, fundo_livre=134, topo_livre=None, largura_mh_real=None,
                    pinos_linha=2, emh=57.5, desvio_stud=0, afast_transv=80, sobre_alma=False,
                    x_max=3050, msd=140.8, vsd=75.94, escorada=True)
        r = verifica(c)
        self.assertEqual(propriedades(p, "Entrada manual")[0], 399520)
        ma = limite_fla(p, "Entrada manual", c.fy)
        self.assertEqual(ma, 90.8)
        regioes = ler_regioes(MODELO+"A;0;3050;6100;140,8\n", c.vao)
        for m, n in ((115.79, 10), (nextafter(115.8, -inf), 10), (115.8, 10),
                     (nextafter(115.8, inf), 11), (115.81, 11)):
            self.assertEqual(secao_critica(c, r, 1525, m, ma), (n, 10))
            linha = criticas_lote(c, regioes, MODELO_CRITICAS+f"A;3050;1525;{m}\n", ma)[0]
            self.assertEqual((linha["requeridos"], linha["disponiveis"]), (n, 10))
        self.assertEqual(quantidade_secao(20, 115.8, 140.8, nextafter(90.8, -inf)), 11)

    def test_b06_ma_periodico_preserva_o_teto(self):
        # Zx = 400000 mm³, Ma,Rd = 1000/11. Com 12 pinos, np é exatamente 1.
        p = Perfil.soldado(190, 128, 128, 15, 15, 10)
        ma = limite_fla(p, "Entrada manual", 250)
        self.assertAlmostEqual(ma, 1000/11)
        self.assertEqual(quantidade_secao(12, 95, 140, ma), 1)
        self.assertEqual(quantidade_secao(12, nextafter(95., inf), 140, ma), 2)

    def test_b07_tres_vezes_a_area_superior(self):
        for t in (12.29, nextafter(12.3, -inf), 12.3, nextafter(12.3, inf), 12.31):
            p = Perfil.soldado(400, 300, 150, t, 8.2, 8)
            c = replace(viga(), perfil=p)
            if t > 12.3:
                with self.assertRaisesRegex(ValueError, "três vezes"):
                    verifica(c)
            else:
                self.assertGreater(verifica(c)["mrd"], 0)
                if t == 12.3:
                    self.assertEqual(p.rho, 1)
