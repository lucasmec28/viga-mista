"""Junções dos CSV de serviço, saltos de momento e malhas sobrepostas por fase."""
import math
import unittest

from calculo import E
from diagramas import MODELO, integrar_diagramas, ler_diagramas


class DiagramasServico(unittest.TestCase):
    def test_rampa_degenerada_rejeitada_com_e_sem_lacuna(self):
        # O CSV de 7,20 m continha uma rampa de aproximadamente 10⁻²² mm.
        for x in ("5e-7", "1e-12"):
            texto = (f"aco;0;{x};0;0;10000\n"
                     "aco;5e-7;5.000000000000001e-7;0;500;10000\n"
                     "aco;5.000000000000001e-7;3600;0;100;10000\n"
                     "aco;3600;7200;100;0;10000\n")
            with self.subTest(x=x), self.assertRaisesRegex(ValueError, "comprimento do trecho"):
                ler_diagramas(MODELO+texto, 7200.)

    def test_trecho_degenerado_antes_ou_apos_unir_as_pontas(self):
        for a,b in ((3000., math.nextafter(3000., math.inf)),
                    (3000., 3000.000001), (2999.9999995, 3000.00000075)):
            texto = ("aco;0;3000;0;50;10000\n"
                     f"aco;{a};{b};50;100;10000\n"
                     f"aco;{b};6000;100;0;10000\n")
            with self.subTest(a=a,b=b), self.assertRaisesRegex(ValueError, "linha 3"):
                ler_diagramas(MODELO+texto, 6000.)

    def test_uniao_dentro_da_tolerancia_preserva_salto_e_apoios(self):
        # M constante na primeira metade, nulo na segunda. CSV fora de ordem.
        for x in ("2999,9999995", "3000", "3000,0000005"):
            texto = (f"aco;{x};5999,9999995;0;0;8000\n"
                     "aco;0,0000005;3000;20;20;8000\n")
            with self.subTest(x=x):
                fases = ler_diagramas(MODELO+texto, 6000.)
                self.assertEqual(fases["aco"], [(0,3000,20,20,8000),(3000,6000,0,0,8000)])
                r = integrar_diagramas(fases, 6000.)
                pico = 3*6000/8
                self.assertAlmostEqual(r["abscissa_mm"], pico, places=9)
                self.assertAlmostEqual(r["flecha_mm"], 20e6*pico**2/(2*E*8000e4), places=10)

    def test_lacuna_e_sobreposicao_acima_da_tolerancia(self):
        for x in ("2999,9999989", "3000,0000011"):
            texto = f"aco;0;3000;0;0;5000\naco;{x};6000;0;5;5000\n"
            with self.subTest(x=x), self.assertRaisesRegex(ValueError, "lacunas"):
                ler_diagramas(MODELO+texto, 6000.)
        with self.assertRaisesRegex(ValueError, "lacunas"):
            ler_diagramas(MODELO+"aco;0;5999,9999989;0;0;5000\n", 6000.)

    def test_pontos_vizinhos_em_fases_distintas_nao_sao_fundidos(self):
        # Momentos opostos se cancelam exceto entre abscissas vizinhas.
        # Nesse intervalo, a média aritmética arredonda para o extremo esquerdo.
        b = math.nextafter(3000., math.inf)
        texto = ("aco;0;3000;0;0;10000\naco;3000;6000;100;100;10000\n"
                 f"curta;0;{b};0;0;10000\ncurta;{b};6000;-100;-100;10000\n")
        fases = ler_diagramas(MODELO+texto, 6000.)
        r = integrar_diagramas(fases, 6000.)
        esperado = 100e6/(E*1e8)*(b-3000)*6000/4
        self.assertAlmostEqual(r["deslocamento_assinado_mm"]/esperado, 1., places=12)
        self.assertAlmostEqual(r["abscissa_mm"], 3000., places=9)

    def test_extremo_de_momento_quase_constante(self):
        # Para M(x)=M0(1+e x/L), x_max/L = 1/2 + e/24 + O(e²).
        for sinal in (1,-1):
            texto = f"aco;0;6000;{100*sinal};{100.00000011*sinal};8000\n"
            fases = ler_diagramas(MODELO+texto, 6000.)
            r = integrar_diagramas(fases, 6000.)
            self.assertAlmostEqual(r["abscissa_mm"], 6000*(.5+1.1e-9/24), places=9)
            self.assertGreater(sinal*r["deslocamento_assinado_mm"], 0)


if __name__ == "__main__":
    unittest.main()
