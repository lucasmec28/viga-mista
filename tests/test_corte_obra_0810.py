"""Cortante mínimo de obra. A leitura do modelo e o equilíbrio são critérios distintos."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, patch

from calculo import Perfil, verifica
from cortantes import MINIMO_OBRA
from equacoes import avaliar
from fases import CENTRAL, TOPO, TRACIONADA, UNIFORME
from fechamento import situacao
from interface_fases import concretagem
from memoria import resumo_diagrama, word
from test_memorias_082 import blocos, caso, equacoes, texto_memoria


PERFIL = Perfil.soldado(400, 180, 180, 12, 12, 8)
VRD = 0.6*400*8*345/1100
LEITURA = "Construção • cortante do aço"


class Form:
    def __init__(self, v, m=0., padrao=UNIFORME, negativo=None):
        self.valores = {"obra/positivo/n":1, "obra/negativo/n":1, "obra/vsd":v,
                        "obra/els":False, "obra/positivo/0/msd/":m, "obra/negativo/0/msd/":0.,
                        "obra/positivo/0/estabilidade":TOPO, "obra/positivo/0/diagrama":padrao,
                        "obra/positivo/0/lb":900., "obra/positivo/0/zg":200.}
        if negativo:
            m1, mc, m2 = negativo
            self.valores.update({"obra/negativo/0/msd/":-m1, "obra/negativo/0/estabilidade":TRACIONADA,
                                 "obra/negativo/0/lb":900., "obra/negativo/0/m2/":m2,
                                 "obra/negativo/0/mcl/":mc})

    def number_input(self, *args, key, **kwargs):
        return self.valores[key]

    selectbox = checkbox = number_input

    def momento(self, texto, key, *args, **kw):
        return self.valores[key]


class CorteObra(TestCase):
    def calcular(self, *args, confirmar=None, **kwargs):
        form = Form(*args, **kwargs)
        with patch("interface_fases.st") as tela:
            checks, trechos, faltas = concretagem(form, PERFIL, "Entrada manual", 345,
                                                  "kN·m", 1., confirmar_binario=confirmar)
        self.mensagens = " ".join(str(c.args[0]) for c in tela.write.call_args_list)
        self.linhas = {nome:s for nome,s,d,u,_ in checks if u=="kN"}
        self.checks, self.trechos, self.faltas = checks, trechos, faltas
        for nome,_,vrd,un,_ in checks:
            if un == "kN":
                self.assertAlmostEqual(vrd, VRD)
        return situacao(checks, faltas, [])

    def test_arredondamento_nao_reduz_o_esforco_de_calculo(self):
        # V nominal 602,182222 kN, VRd 602,181818 kN. Dentro da resolução de entrada.
        for m, padrao, v in ((135.491, UNIFORME, 602.180), (270.982, CENTRAL, 602.181)):
            with self.subTest(padrao=padrao):
                self.assertEqual(self.calcular(v, m, padrao), "REPROVADO")
                self.assertFalse(self.faltas)
                self.assertAlmostEqual(self.linhas[MINIMO_OBRA], 4*135.491/.9)
                self.assertEqual(self.linhas[LEITURA], v)
                self.assertIn("602,1822 / 602,1818", self.mensagens)
        self.assertEqual(self.calcular(602.18, negativo=(-280.,-9.018,-280.)), "REPROVADO")
        self.assertFalse(self.faltas)
        self.assertAlmostEqual(self.linhas[MINIMO_OBRA], 2*(280-9.018)/.9)

    def test_sem_leitura_ou_com_leitura_insuficiente(self):
        for v in (None, 100.):
            for m, estado in ((112.5, "PENDENTE"), (157.5, "REPROVADO")):
                with self.subTest(v=v,m=m):
                    self.assertEqual(self.calcular(v,m), estado)
                    self.assertTrue(self.faltas)
                    self.assertEqual(self.linhas[MINIMO_OBRA], 4*m/.9)
                    self.assertEqual(LEITURA in self.linhas, v is not None)
                    if v is None:
                        self.assertIn("Falta informar", resumo_diagrama(self.trechos[0]["equilibrio_obra"]))

    def test_esforco_do_modelo_igual_ou_superior(self):
        for v, esperado in ((600.,"ATENDE"), (602.,"ATENDE"), (605.,"REPROVADO")):
            self.assertEqual(self.calcular(v,135.), esperado)
            self.assertEqual(self.linhas, {LEITURA:v})

    def test_binario_documentado_nao_exclui_trecho_tabelado(self):
        # A secante do negativo exige 666,667 kN na ausência de binário.
        negativo = (-300.,0.,-300.)
        confirmar = Mock(return_value=True)
        self.assertEqual(self.calcular(500., 112.5, negativo=negativo), "REPROVADO")
        self.assertAlmostEqual(self.linhas[MINIMO_OBRA], 600/.9)
        self.assertEqual(self.calcular(500., 112.5, negativo=negativo, confirmar=confirmar), "ATENDE")
        self.assertEqual(confirmar.call_args.args[0], "binario_obra")
        self.assertTrue(self.trechos[1]["equilibrio_obra"]["binario_declarado"])
        self.assertEqual(self.linhas, {LEITURA:500.})
        self.assertEqual(self.calcular(500., 144., negativo=negativo, confirmar=confirmar), "REPROVADO")
        self.assertEqual(self.linhas[MINIMO_OBRA], 640.)
        self.assertTrue(self.faltas)
        self.assertEqual(self.calcular(610., negativo=negativo, confirmar=confirmar), "REPROVADO")
        self.assertEqual(self.linhas, {LEITURA:610.})

    def test_memoria_de_calculo_separa_o_minimo_da_leitura(self):
        c = replace(caso(), perfil=PERFIL)
        r = verifica(c)
        for v in (None, 602.18):
            self.calcular(v,135.491)
            itens = blocos(c,r,r["checks"]+self.checks,{"resistências_por_trecho":self.trechos})
            self.assertAlmostEqual(equacoes(itens)["V_diag_obra"],4*135.491/.9)
            self.assertIn(MINIMO_OBRA, texto_memoria(itens))
            criterio = next(t for k,t in itens if k=="criterio" and t[0]==MINIMO_OBRA)
            _,_,a,b,valores,_,_,_ = criterio
            self.assertAlmostEqual(avaliar(a,valores),4*135.491/.9)
            self.assertAlmostEqual(avaliar(b,valores),VRD)
            self.assertTrue(word(itens).startswith(b"PK"))
