"""D06 • conciliar a condição construtiva com os esforços informados."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from fechamento import ESTUDO
from interface_fases import OBRA_ZERADA, conferir_pre_cura


class PreCura(unittest.TestCase):
    def setUp(self):
        self.campos = {"obra/positivo/0/msd/kN·m": 0., "obra/negativo/0/msd/kN·m": 0.,
                       "obra/vsd": 0.}
        self.dados = dict(escorada=False, campos=self.campos, momentos=[0., 40., 20.],
                          momentos_flecha=[(0., 0.), (40., 0.), (20., 0.)],
                          els_apoios={}, diagramas=None)

    def conferir(self, **trocas):
        return conferir_pre_cura(**{**self.dados, **trocas})

    def test_zeros_explicitos_com_ou_sem_conversor(self):
        for carga in (None, 0., 9.52):
            with self.subTest(carga=carga):
                alertas = self.conferir(cp_obra_kn_m=carga)
                self.assertEqual(len(alertas), 1)
                self.assertTrue(alertas[0].startswith(OBRA_ZERADA))
                if carga:
                    self.assertIn("9,52 kN/m", alertas[0])
                self.assertFalse(self.conferir(escorada=True, cp_obra_kn_m=carga))

    def test_trechos_e_campos_em_branco_nao_equivalem_a_zero(self):
        for nome in self.campos:
            self.assertFalse(self.conferir(campos={**self.campos, nome: None}))
        self.assertFalse(self.conferir(campos={}))
        campos = {k.replace("kN·m", "kgf·m"): v for k, v in self.campos.items()}
        campos["obra/negativo/1/msd/kgf·m"] = 0.
        self.assertTrue(self.conferir(campos=campos)[0].startswith(OBRA_ZERADA))
        campos["obra/negativo/1/msd/kgf·m"] = 2500.
        avisos = self.conferir(campos=campos)
        self.assertIn("pré-cura está zerada em", avisos[0])
        self.assertNotIn(OBRA_ZERADA, avisos[0])

    def test_diagramas_apoios_e_flecha_externa(self):
        for outras in (dict(momentos_flecha=[]), dict(momentos=[], momentos_flecha=[]),
                       dict(momentos_flecha=[], diagramas={"extremos_pre_cura_kNm": [0., 0.]}),
                       dict(els_apoios={"esquerdo": (0., -15.)})):
            self.assertTrue(self.conferir(**outras)[0].startswith(OBRA_ZERADA))
        for outras in (dict(momentos_flecha=[], diagramas={"extremos_pre_cura_kNm": [-8., 0.]}),
                       dict(els_apoios={"esquerdo": (-5., -10.)}),
                       dict(campos={**self.campos, "obra/flecha": 0.3}),
                       dict(momentos_flecha=[(8., 0.)]), dict(momentos=[2., 40., 20.])):
            avisos = self.conferir(**outras)
            self.assertTrue(avisos)
            self.assertFalse(any(m.startswith(OBRA_ZERADA) for m in avisos))


class TelaPreCura(unittest.TestCase):
    def rodar(self, *entradas):
        for prefixo, valor in entradas:
            campo = next(w for tipo in ("number_input", "text_input", "checkbox", "selectbox")
                         for w in self.tela.get(tipo) if w.label.startswith(prefixo))
            campo.set_value(valor)
        self.baixar.reset_mock()
        self.tela.run()
        self.assertFalse(self.tela.exception)
        return json.loads(next(c.args[1] for c in self.baixar.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=45)
        self.rodar()
        self.rodar(("Identificação da viga", "Ensaio D06"), ("Especificação do aço", "Aço de ensaio"),
                   ("Vão da viga", 8230.), ("Momento positivo máximo", 103.11),
                   ("Construção • momento positivo", 0.), ("Construção • momento negativo", 0.),
                   ("Construção • máximo", 0.), ("A envoltória", "Não"), ("Pinos por estação", 2),
                   ("Condição construtiva", "Escorada conforme L.1.1.2 g"),
                   ("Inserir momentos", True), ("Conferir flecha (ELS)", True))
        self.rodar(("Pós-cura de curta", 23.65), ("M de carga uniforme em todo o vão · Pós-cura de curta", 23.65))

    def fechar(self):
        self.rodar(("Confirmei que não há", True), ("Confirmei no modelo", True))
        for w in self.tela.text_input:
            if w.key.startswith("fechamento/"):
                w.set_value("Modelo fictício R01, ELU 1 e ELS 2, seção 4")
        self.rodar()
        return self.rodar(("O responsável conferiu", True))

    def importar(self, dados):
        self.tela.file_uploader[0].set_value(("fases.json", json.dumps(dados).encode(), "application/json"))
        self.rodar()
        next(w for w in self.tela.button if w.label.startswith("Importar caso")).click()
        caso = self.rodar()
        self.assertFalse(self.tela.error)
        return caso

    def test_zeros_exigem_confirmacao_especifica_e_referencia_atual(self):
        self.assertEqual(self.fechar()["situacao"], "ATENDE")
        self.rodar(("Condição construtiva", "Esforços relevantes no aço antes da cura"))
        sem = self.fechar()
        self.assertEqual(sem["situacao"], "PENDENTE")
        self.assertTrue(sem["alertas_pre_cura"][0].startswith(OBRA_ZERADA))
        self.assertNotIn("pre_cura", sem["excecoes_conferidas"])
        campo = next(w for w in self.tela.checkbox if str(w.key).startswith("excecao/") and "/pre_cura/" in w.key)
        campo.check()
        self.rodar()
        ok = self.fechar()
        self.assertEqual(ok["situacao"], "ATENDE")
        self.assertIn("pre_cura", ok["excecoes_conferidas"])
        self.assertIn("pre_cura", ok["referencias_fechamento"]["referencias"])
        self.assertEqual(self.importar(ok)["situacao"], "ATENDE")
        sem_ref = self.rodar(("Conciliação da pré-cura", ""))
        self.assertEqual(sem_ref["situacao"], "PENDENTE")
        alterado = self.rodar(("Pós-cura de curta", 24.))
        self.assertNotIn("pre_cura", alterado["excecoes_conferidas"])
        self.assertEqual(alterado["situacao"], "PENDENTE")
        antigo = self.importar({**ok, "versão": "0.8.7"})
        self.assertEqual(antigo["situacao"], "PENDENTE")
        self.assertNotIn("pre_cura", antigo["excecoes_conferidas"])
        self.assertTrue(antigo["alertas_pre_cura"][0].startswith(OBRA_ZERADA))

    def test_estudo_preserva_o_calculo_e_o_alerta(self):
        dados = self.rodar(("Critério de fechamento", ESTUDO),
                           ("Condição construtiva", "Esforços relevantes no aço antes da cura"))
        self.assertTrue(dados["alertas_pre_cura"][0].startswith(OBRA_ZERADA))
        self.assertTrue(dados["flecha_por_momentos"])
        self.assertNotEqual(dados["situacao"], "ATENDE")
        self.assertNotIn("pre_cura", dados["excecoes_conferidas"])
        self.assertFalse(any(str(w.key).startswith("excecao/") for w in self.tela.checkbox))
