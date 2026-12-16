"""E04. Uma abertura em hF/2 deve pertencer ao corte usado para obter bF."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import geometria_nervura, verifica
from catalogos import MODOS_BF, NERVURAS
from test_deck_083 import MEDIDO, POLY, corte


class Geometria(TestCase):
    def test_corte_parcial_passo_interno_e_emenda(self):
        c = corte(topo_livre=None, paredes_retas=True)
        for mh in (134., 140.):
            with self.assertRaisesRegex(ValueError, "passo"):
                verifica(replace(c, largura_mh_real=mh, emh=(mh-19)/2))
        # 2 × 120 − 58 = 182. A seção cabe no passo interno de 210,
        # mas a mesma largura no passo reduzido de uma emenda já não cabe.
        c = replace(c, largura_mh_real=120., emh=50.5)
        geometria_nervura(c, 182.001)
        with self.assertRaisesRegex(ValueError, "passo"):
            geometria_nervura(c, 182.)

    def test_topo_estreito_e_paredes_escalonadas(self):
        c = corte(topo_livre=None, fundo_livre=160., largura_mh_real=130.,
                  bf_nervura=100., emh=55.5, paredes_retas=True)
        self.assertEqual(verifica(c)["rp"], .75)
        with self.assertRaisesRegex(ValueError, "topo"):
            verifica(replace(c, bf_nervura=100.001))
        # Em seção escalonada a largura média e a largura a meia altura
        # são dados distintos. O corte deve ser comprovado no fechamento.
        c = replace(c, fundo_livre=None, largura_mh_real=45., emh=13.)
        with self.assertRaisesRegex(ValueError, "hF/2"):
            verifica(c)
        self.assertEqual(verifica(replace(c, paredes_retas=False))["rp"], .60)


class Formulario(TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),
                                     default_timeout=40)
        self.rodar()

    def campo(self, rotulo):
        return next(w for tipo in ("selectbox", "checkbox", "number_input", "radio")
                    for w in self.app.get(tipo) if w.label.startswith(rotulo))

    def rodar(self, *entradas):
        for titulo, valor in entradas:
            self.campo(titulo).set_value(valor)
        with patch("streamlit.download_button",return_value=False) as baixar:
            self.app.run()
            self.assertFalse(self.app.exception)
            return json.loads(next(c.args[1] for c in baixar.call_args_list
                                   if c.args[0] == "Exportar caso em JSON"))

    def bloqueado(self, dados, motivo):
        self.assertNotEqual(dados["situacao"], "ATENDE")
        self.assertTrue(any(motivo in v for v in dados["pendente"]), dados["pendente"])
        self.assertFalse(self.app.metric)
        self.assertFalse(any("memória em" in w.label for w in self.app.get("download_button")))

    def test_59s_menor_folga_e_entradas_incompativeis(self):
        self.assertEqual((NERVURAS[POLY].fundo_conservador, NERVURAS[POLY].topo_nominal), (58,126))
        self.rodar(("Steel deck",POLY), ("Perfil de aço","W 250 × 25,3"),
                   ("Altura do pino após",100.), ("Usar a largura de referência",False))
        titulo = "Largura livre da nervura na meia altura"
        d = self.rodar((titulo,92.))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual([(x["n"],x["minimo_pinos"]) for x in d["interacao_trechos"]],
                         [(15,17),(15,17)])
        self.bloqueado(self.rodar((titulo,140.)), "222")
        self.bloqueado(self.rodar((titulo,119.)), "média")
        self.rodar(("Posição do stud",MEDIDO))
        self.bloqueado(self.rodar((titulo,140.),("Menor eₘₕ",60.5)), "222")
        d = self.rodar((titulo,92.), ("Menor eₘₕ",36.5))
        self.assertEqual(d["interacao_trechos"][0]["minimo_pinos"],17)

    def test_manual_exige_coerencia_e_especial_exige_detalhe(self):
        titulo = "Largura da nervura bF"
        cotas = (("Largura bF adotada",100.), ("Largura livre da nervura na meia altura",45.))
        self.rodar((titulo,MODOS_BF[2]),("Usar a largura de referência",False))
        self.bloqueado(self.rodar(*cotas), "hF/2")
        self.rodar((titulo,MODOS_BF[3]))
        self.assertIsNone(self.campo("Largura livre da nervura na meia altura").value)
        self.assertIsNone(self.campo("Largura bF adotada").value)
        d = self.rodar(*cotas)
        self.assertTrue(self.app.metric)
        self.assertTrue(any("seção especial" in v for v in d["verificacoes_externas_pendentes"]))
        self.assertNotEqual(d["situacao"],"ATENDE")
