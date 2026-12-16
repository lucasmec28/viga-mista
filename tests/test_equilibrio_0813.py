"""Um cortante não nulo exige algum momento na combinação correspondente."""
import json
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from arquivos import VINCULO
from equilibrio import conferir_equilibrio
from fechamento import situacao
from interface_fases import FIXA, concretagem
from test_corte_obra_0810 import Form, PERFIL
from test_interacao_elu import principal


class Equilibrio(TestCase):
    def test_apoios_nulos_e_ausentes(self):
        c = replace(principal(), largura_por_vao=False, vao=9000., nulo_esq=0.,
                    x_max=4500., nulo_dir=9000., msd=0., vsd=120.)
        apoios = {lado: {"msd": 0.} for lado in ("esquerdo", "direito")}
        eq = conferir_equilibrio(c, apoios)
        self.assertTrue(eq["bloqueia"])
        self.assertFalse(eq["exige_justificativa"])
        self.assertIn("tramo contínuo", eq["mensagem"])
        self.assertIn("dM/dx = V", eq["mensagem"])
        for variante in (replace(c, vsd=0.), replace(c, msd=.001), replace(c, nulo_esq=100.),
                         replace(c, nulo_dir=8000.)):
            self.assertFalse(conferir_equilibrio(variante, apoios)["bloqueia"])
        for lado in apoios:
            for leitura in ({}, {"msd": None}, {"msd": 15.}):
                self.assertFalse(conferir_equilibrio(c, {**apoios, lado: leitura})["bloqueia"])
        self.assertFalse(conferir_equilibrio(c)["mensagem"])

    def test_obra_todos_os_trechos_e_ambos_os_sinais(self):
        confirmar = Mock(return_value=True)
        for v, m, esperado in ((120., 0., "PENDENTE"), (650., 0., "REPROVADO"),
                               (0., 0., "ATENDE"), (120., None, "PENDENTE"), (120., 1., "ATENDE")):
            form = Form(v)
            form.valores.update({"obra/positivo/n": 2, "obra/positivo/1/msd/": m})
            for campo in ("estabilidade", "lb", "zg", "diagrama"):
                form.valores["obra/positivo/1/"+campo] = form.valores["obra/positivo/0/"+campo]
            with self.subTest(v=v, m=m), patch("interface_fases.st"):
                checks, _, faltas = concretagem(form, PERFIL, "Entrada manual", 345., "kN·m", 1.,
                                                confirmar_binario=confirmar)
                self.assertEqual(situacao(checks, faltas, []), esperado)
                self.assertEqual("dM/dx = V" in " ".join(faltas), v > 0 and m == 0)
                self.assertTrue(any(u == "kN" and valor == v for _, valor, _, u, _ in checks))
        confirmar.assert_not_called()

    def test_tela_separa_concretagem_e_fase_final(self):
        baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        t = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=45)

        def editar(*pares):
            for prefixo, valor in pares:
                next(w for w in [*t.selectbox, *t.number_input] if w.label.startswith(prefixo)).set_value(valor)
            baixar.reset_mock()
            t.run()
            self.assertFalse(t.exception)
            return json.loads(next(c.args[1] for c in baixar.call_args_list if c.args[0]=="Exportar caso em JSON"))

        editar()
        editar((VINCULO, FIXA), ("Vão da viga", 9000.), ("Construção • momento positivo", 0.),
               ("Construção • momento negativo", 0.), ("Construção • máximo", 120.))
        d = editar(("Momento negativo • apoio esquerdo", 0.), ("Momento negativo • apoio direito", 0.),
                   ("Momento positivo máximo", 0.), ("Cortante máximo", 120.),
                   ("Primeiro ponto de momento", 0.), ("Segundo ponto de momento", 9000.),
                   ("Posição do máximo positivo", 4500.))
        self.assertTrue(d["equilibrio_elu"]["bloqueia"])
        self.assertEqual(sum("dM/dx = V" in p for p in d["pendente"]), 2)
        self.assertNotEqual(d["situacao"], "ATENDE")
        d = editar(("Momento positivo máximo", 80.))
        self.assertFalse(d["equilibrio_elu"]["bloqueia"])
        self.assertTrue(any(p.startswith("Construção") and "dM/dx = V" in p for p in d["pendente"]))
        d = editar(("Construção • máximo", 0.))
        self.assertNotIn("dM/dx = V", " ".join(d["pendente"]))
