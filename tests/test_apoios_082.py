"""A06 e A09. Mesma combinação e mesma rigidez em todas as saídas."""
from dataclasses import replace
from math import sqrt
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Caso, verifica
from catalogos import perfil_catalogo
from equacoes import desenvolvimento
from fases import DIST_SIMPL, TRACIONADA, negativo_misto, resistencia_aco
from fechamento import tensoes_elasticas_apoio
from interface_fases import FIXA, resultados_apoio, validar_diagrama_apoio
from memoria import conteudo


NOME = "W 310 × 38,7"
APP = Path(__file__).resolve().parents[1] / "app.py"


def tramo():
    zero = 4500 * (1 - 1 / sqrt(3))
    return Caso(perfil_catalogo(NOME), 9000, 345, 30, 27000, 50, 110, 812.5, 812.5,
                134, True, 19, 450, 95, 105, 10, 1, 0, 100, 100, 0, False, 100,
                62.5, 83.333, 4500, True, zero, 9000-zero, exige_completa=True)


class DiagramaAssinado(unittest.TestCase):
    def setUp(self):
        self.c = tramo()
        self.apoios = {"esquerdo": {"msd": 125.}, "direito": {"msd": 125.}}

    def test_extremos_e_pico(self):
        for lado in self.apoios:
            for m2, mcl, erro in [(-125., 62.5, None), (125., 62.5, "M2"),
                                  (-120., 62.5, "M2"), (-125., 60., "MCL")]:
                with self.subTest(lado=lado, m2=m2, mcl=mcl):
                    dados = resistencia_aco(self.c.perfil, NOME, 345, TRACIONADA, lb=9000,
                                            m1=-125., m2=m2, mcl=mcl)
                    entrada = dict(titulo="Momento negativo • apoio "+lado, msd=125., aco=dados)
                    if erro:
                        with self.assertRaisesRegex(ValueError, erro):
                            resultados_apoio(self.c, {}, NOME, lado, entrada, self.apoios)
                    else:
                        checks, detalhe = resultados_apoio(self.c, {}, NOME, lado, entrada, self.apoios)
                        self.assertAlmostEqual(detalhe["cb"], 3.)
                        self.assertAlmostEqual(detalhe["mrd"], 118.40922887, places=6)
                        self.assertGreater(checks[0][1], checks[0][2])

    def test_coordenadas_de_contencao_intermediaria(self):
        c = replace(self.c, nulo_esq=1800., nulo_dir=7600., x_max=4100.)
        # A partir do apoio direito, x = 9000 - Lb. O segundo zero está a 1400 mm.
        validar_diagrama_apoio(c, "direito", dict(lb=1400., m2=0., mcl=-56.), self.apoios)
        validar_diagrama_apoio(c, "esquerdo", dict(lb=3500., m2=45., mcl=-4.), self.apoios)
        for lb, m2, mcl, campo in [(1400., 5., -56., "M2"), (2800., 34., 1., "MCL"),
                                    (4900., 60., 25., "M2"), (4000., 55., -30., "MCL"),
                                    (4000., 75., 20., "M2"), (8000., -135., 55., "M2"),
                                    (9001., -125., 62., "Lb")]:
            with self.subTest(lb=lb, m2=m2, mcl=mcl), self.assertRaisesRegex(ValueError, campo):
                validar_diagrama_apoio(c, "direito", dict(lb=lb, m2=m2, mcl=mcl), self.apoios)

    def test_conferencia_do_centro_sem_pico_central(self):
        c = replace(self.c, x_max=4550.)
        self.apoios["direito"]["aco"] = dict(metodo=TRACIONADA, lb=9000., mcl=59.)
        with self.assertRaisesRegex(ValueError, "MCL difere"):
            validar_diagrama_apoio(c, "esquerdo", dict(lb=9000., m2=-125., mcl=57.), self.apoios)

    def test_apoio_articulado_e_aviso_em_kgf_m(self):
        c = replace(self.c, nulo_dir=9000.)
        self.apoios["direito"]["msd"] = 0.
        validar_diagrama_apoio(c, "esquerdo", dict(lb=9000., m2=0., mcl=62.5), self.apoios)
        with self.assertRaisesRegex(ValueError, "6250 kgf·m"):
            validar_diagrama_apoio(c, "esquerdo", dict(lb=9000., m2=0., mcl=62.), self.apoios,
                                   "kgf·m", .01)

    def test_interface_transmite_os_dois_apoios(self):
        a = AppTest.from_file(str(APP), default_timeout=40).run()

        def mudar(chave, valor, categoria="number_input"):
            getattr(a, categoria)(key="vm/0/"+chave).set_value(valor)

        mudar("Vínculos da viga na fase final", FIXA, "selectbox")
        mudar("Vão da viga entre eixos de apoio (mm)", 9000.)
        a.run()
        for k, valor in [("positivo/kN·m", 62.5), ("vsd", 83.333), ("zero_e", self.c.nulo_esq),
                         ("xmax", 4500.), ("zero_d", self.c.fim_positivo),
                         ("esquerdo/msd/kN·m", 125.), ("direito/msd/kN·m", 125.)]:
            mudar("final/"+k, valor)
        a.run()
        for lado in self.apoios:
            mudar(f"final/{lado}/estabilidade", TRACIONADA, "selectbox")
        a.run()
        for lado in self.apoios:
            mudar(f"final/{lado}/lb", 9000.)
            mudar(f"final/{lado}/mcl/kN·m", 62.5)
            mudar(f"final/{lado}/m2/kN·m", -125.)
        with patch("memoria.conteudo", wraps=conteudo) as mc:
            a.run()
            self.assertFalse(a.exception)
            meta = mc.call_args.args[3]
            self.assertEqual(len(meta["resistências_por_trecho"]), 2)
            self.assertTrue(any("M2 = -125" in e.value for e in a.caption))
            mudar("final/direito/m2/kN·m", 125.)
            a.run()
            self.assertFalse(a.exception)
            meta = mc.call_args.args[3]
            self.assertTrue(any("M2" in e and "-125" in e for e in meta["pendente"]))
            self.assertEqual(len(meta["resistências_por_trecho"]), 1)
            self.assertFalse(a.success)
            # O apoio direito governa nos dois cálculos de FLT do vão completo.
            mudar("final/direito/m2/kN·m", -125.)
            mudar("final/direito/msd/kN·m", 150.)
            mudar("final/esquerdo/m2/kN·m", -150.)
            a.run()
            self.assertFalse(a.exception)
            detalhes = mc.call_args.args[3]["resistências_por_trecho"]
            self.assertEqual(len(detalhes), 2)
            for d in detalhes:
                self.assertEqual((d["m1"], d["m2"], d["msd"]), (-150., -125., 150.))
            self.assertEqual(detalhes[0]["cb"], detalhes[1]["cb"])


class RigidezFissurada(unittest.TestCase):
    def test_centroide_inercia_e_memoria(self):
        c = tramo()
        for h, area, alvo in [(110., 500., 11203.31), (140., 800., 13627.05)]:
            caso = replace(c, altura_laje=h)
            r = verifica(caso)
            apoio = negativo_misto(caso, r, NOME, "esquerdo", area, 500., 30., DIST_SIMPL, cdist=1.3)
            e = tensoes_elasticas_apoio(caso, apoio, 0., -80.)
            self.assertAlmostEqual(apoio["ineg"]/1e4, alvo, delta=.005)
            self.assertEqual(apoio["y_neg"], e["y_mm"])
            self.assertEqual(apoio["ineg"], e["ix_mm4"])
            self.assertAlmostEqual(apoio["area_equiv"], 1.05 * area)
            self.assertAlmostEqual(apoio["ts"], area * 500 / 1150)
            meta = {"resistências_por_trecho": [dict(apoio, titulo="Apoio", mesa="inferior")]}
            eqs = {v.nome: v.resultado for k, v in desenvolvimento(caso, r, r["checks"], meta) if k == "eq"}
            self.assertAlmostEqual(eqs["I_neg"]/1e4, alvo, delta=.005)

    def test_sem_interacao_no_apoio(self):
        c = replace(tramo(), nulo_esq=150.)
        r = verifica(c)
        apoio = negativo_misto(c, r, NOME, "esquerdo", 500., 500., 30., DIST_SIMPL, cdist=1.3)
        self.assertLess(apoio["pinos"], apoio["exigidos"])
        with self.assertRaisesRegex(ValueError, "interação completa"):
            tensoes_elasticas_apoio(c, apoio, 0., -80.)
        meta = {"resistências_por_trecho": [dict(apoio, titulo="Apoio", mesa="inferior")]}
        self.assertFalse(any(k == "eq" and v.nome == "I_neg" for k, v in desenvolvimento(c, r, r["checks"], meta)))
