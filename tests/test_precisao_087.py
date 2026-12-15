"""C03. Limites inclusivos de esbeltez com cotas decimais e valores adjacentes."""
from dataclasses import replace
from math import inf, nextafter
from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from calculo import Perfil, alma_compacta, cortante_aco, ramo_cortante, verifica
from equacoes import avaliar, desenvolvimento
from fases import CONTINUA, DIST_MCR, limites_locais, negativo_misto, resistencia_aco
from test_calculo import referencia


def vizinhos(valor):
    return nextafter(valor, -inf), valor, nextafter(valor, inf)


class Esbeltez(TestCase):
    def test_dominio_plastico_da_alma(self):
        # (514,20 - 16) / 5,3 = 94 = 3,76 × √(200000 / 320).
        for d in (514.19, *vizinhos(514.2), 514.21):
            with self.subTest(d=d):
                p = Perfil.soldado(d, 150, 150, 8, 8, 5.3)
                c = replace(referencia(), perfil=p, fy=320)
                self.assertEqual(alma_compacta(p, 320), d <= 514.2)
                if d <= 514.2:
                    self.assertGreater(verifica(c)["mrd"], 0)
                    self.assertGreater(resistencia_aco(p, "Entrada manual", 320, CONTINUA)["mrd"], 0)
                else:
                    with self.assertRaisesRegex(ValueError, "domínio plástico"):
                        verifica(c)
                    with self.assertRaisesRegex(ValueError, "domínio compacto"):
                        resistencia_aco(p, "Entrada manual", 320, CONTINUA)

    def test_altura_plana_tabelada_preservada(self):
        # A altura plana do laminado desconta os raios. Não usar d - 2tf.
        for h in vizinhos(498.2):
            p = Perfil(532, 150, 5.3, 8, h, 5300, 22500e4)
            self.assertEqual(alma_compacta(p, 320), h <= 498.2)

    def test_limite_da_mesa_na_fase_de_aco(self):
        # 157,7 / (2 × 8,3) = 0,38 × √(200000 / 320).
        for b in vizinhos(157.7):
            p = Perfil.soldado(400, b, b, 8.3, 8.3, 6)
            if b <= 157.7:
                self.assertGreater(resistencia_aco(p, "Entrada manual", 320, CONTINUA)["mrd"], 0)
            else:
                with self.assertRaisesRegex(ValueError, "domínio compacto"):
                    resistencia_aco(p, "Entrada manual", 320, CONTINUA)

    def test_cortante_limites_e_equacoes_da_memoria(self):
        # Para fy = 427,2, a raiz vale 50 e os limites são 55 e 68,5.
        for limite in (348.8, 429.8):
            for d in vizinhos(limite):
                with self.subTest(d=d):
                    p = Perfil.soldado(d, 150, 150, 9.4, 9.4, 6)
                    c = replace(referencia(), perfil=p, fy=427.2, vsd=481)
                    r = verifica(c)
                    ramo = "plástico" if d <= 348.8 else "intermediário" if d <= 429.8 else "elástico"
                    self.assertEqual(ramo_cortante(p, 427.2), ramo)
                    razao = 55*6/(d-18.8)
                    cv = 1 if d <= 348.8 else razao if d <= 429.8 else 1.24*razao**2
                    esperado = cv*.6*d*6*427.2/1100
                    self.assertAlmostEqual(cortante_aco(p, 427.2), esperado)
                    self.assertAlmostEqual(r["vrd"], esperado)
                    if limite == 429.8:
                        self.assertEqual(r["vrd"] >= 481, d <= 429.8)
                    if d == 429.8:
                        self.assertAlmostEqual(r["vrd"], 482.480303649635)
                    blocos = desenvolvimento(c, r, r["checks"], {})
                    self.assertTrue(any("ramo "+ramo in s for t, s in blocos if t=="p"))
                    eq = {f.nome:f for t, f in blocos if t=="eq"}
                    for nome, valor in (("C_v", cv), ("V_Rd", esperado)):
                        f = eq[nome]
                        self.assertAlmostEqual(f.resultado, valor)
                        self.assertAlmostEqual(avaliar(f.expr, f.valores), valor)

    def test_limite_da_alma_na_verificacao_externa(self):
        # (771,25 - 16) / 5,3 = 142,5 = 5,70 × √(200000 / 320).
        for d in vizinhos(771.25):
            p = Perfil.soldado(d, 150, 150, 8, 8, 5.3)
            limites = limites_locais(p, "Entrada manual", 320)
            self.assertEqual("mrd_fla" in limites, d <= 771.25)
            if d == 771.25:
                self.assertAlmostEqual(limites["mrd_fla"], p.inercia/(d/2)*320/1.1e6)

    def test_altura_da_alma_com_armadura_no_apoio(self):
        # As = 220,8 mm² desloca a linha neutra em 27,5 mm.
        # hp = 509 + 2 × 27,5 = 564 mm e hp/tw = 94.
        p = Perfil.soldado(525, 150, 150, 8, 8, 6)
        c = replace(referencia(), perfil=p, fy=320, nulo_esq=1500)
        r = verifica(c)
        for area in vizinhos(220.8):
            args = (c, r, "Entrada manual", "esquerdo", area, 500, 30, DIST_MCR)
            if area <= 220.8:
                self.assertAlmostEqual(negativo_misto(*args, mcr=500)["hp"], 564)
            else:
                with self.assertRaisesRegex(ValueError, "compacidade"):
                    negativo_misto(*args, mcr=500)

    def test_formulario_fla_e_cortante(self):
        a = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=35).run()

        def campo(prefixo, tipo="number_input"):
            return next(w for w in getattr(a, tipo) if w.label.startswith(prefixo))

        campo("Perfil de aço", "selectbox").select("Entrada manual")
        campo("Há cargas concentradas", "checkbox").check().run()
        for d, tf, tw, fy in ((514.2, 8., 5.3, 320.), (429.8, 9.4, 6., 427.2)):
            campo("Altura d (mm)").set_value(d)
            for lado in ("superior", "inferior"):
                campo("Espessura da mesa "+lado).set_value(tf)
                campo("Largura da mesa "+lado).set_value(150.)
            campo("Espessura da alma").set_value(tw)
            campo("fy do perfil").set_value(fy)
            campo("Cortante máximo").set_value(481.).run()
            self.assertFalse(a.exception)
            self.assertTrue(campo("Ma,Rd do perfil isolado para FLA").disabled)
        tabela = next(t.value for t in a.dataframe if "Verificação" in t.value)
        linha = tabela[tabela["Verificação"] == "Cortante vertical"].iloc[0]
        self.assertEqual(linha["Resistente ou disponível"], "482,48")
        self.assertEqual(linha["Resultado"], "Atende")
