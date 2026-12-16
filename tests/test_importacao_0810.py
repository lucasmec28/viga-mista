"""Regressões da interface com dados sintéticos, sem arquivos de projeto."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import FATOR_KGF, FORMATO, VAO, ler_caso
from interface_fases import validar_ordenada

APP = Path(__file__).resolve().parents[1] / "app.py"


class Estado0810(unittest.TestCase):
    def setUp(self):
        gravador = patch("streamlit.download_button", return_value=False)
        self.download = gravador.start()
        self.addCleanup(gravador.stop)
        self.app = AppTest.from_file(str(APP), default_timeout=90)
        self.inicial = self.editar()

    def campo(self, prefixo):
        itens = [w for tipo in ("text_input", "number_input", "checkbox", "radio", "selectbox", "button")
                 for w in self.app.get(tipo) if w.label.startswith(prefixo)]
        self.assertEqual(len(itens), 1, prefixo)
        return itens[0]

    def editar(self, *pares):
        for nome, valor in pares:
            self.campo(nome).set_value(valor)
        self.download.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(c.args[1] for c in reversed(self.download.call_args_list)
                               if c.args[0] == "Exportar caso em JSON"))

    def abrir(self, caso):
        self.app.file_uploader[0].upload("ensaio.json", json.dumps(caso).encode(), "application/json")
        self.editar()
        self.campo("Importar caso").click()
        return self.editar()

    def test_legado_sem_nucleo_ou_com_fator_inativo_invalido(self):
        f = self.inicial["formulario"]
        salvo = self.editar(("Identificação da viga", "Não substituir"), ("Momento positivo máximo", 178.))
        for campos in ({"Identificação da viga ou combinação": "V sem dados"},
                       {k: v for k, v in f.items() if k != VAO},
                       {k: v for k, v in f.items() if k != "msdkN·m"},
                       {**f, FATOR_KGF: "não numérico"}):
            with self.subTest(campos=len(campos)):
                d = {"versão": "0.7.0", "formato": FORMATO, "formulario": campos}
                with self.assertRaises(ValueError):
                    ler_caso(json.dumps(d))
                self.assertEqual(self.abrir(d), salvo)
                self.assertTrue(any("preservado" in e.value for e in self.app.error))
        convertido = self.editar(("Unidade dos momentos", "kgf·m"))
        self.assertEqual(convertido["formulario"]["msdkgf·m"], 17800.)
        self.assertEqual(self.editar(("Unidade dos momentos", "kN·m")), salvo)
        # A ausência de um campo posterior à versão antiga continua permitida.
        valido = {"versão": "0.7.0", "formato": FORMATO,
                  "formulario": {k: v for k, v in f.items() if k != "final/neg_interno/status"}}
        aberto = self.abrir(valido)
        self.assertEqual(aberto["formulario"]["msdkN·m"], 120.)
        self.assertFalse(any("preservado" in e.value for e in self.app.error))

    def test_fechamento_e_equilibrio_invariantes_ao_seletor(self):
        self.editar(("Identificação da viga", "Ensaio sintético"),
                    ("Especificação do aço", "Aço sintético"),
                    ("Nervuras em relação", "Paralelas"), ("A envoltória", "Não"),
                    ("Momento positivo máximo", 120.01), ("Cortante máximo", 36.92),
                    ("Condição construtiva", "Escorada conforme L.1.1.2 g"),
                    ("Construção • momento positivo", 0.), ("Construção • momento negativo", 0.),
                    ("Construção • máximo", 0.), ("Inserir momentos de serviço", True),
                    ("Conferir flecha (ELS)", True))
        self.editar(("Espaçamento longitudinal", 150.), ("Confirmei que não há", True),
                    ("Pós-cura de curta", 18.), ("M de carga uniforme em todo o vão · Pós-cura de curta", 18.))
        for w in self.app.text_input:
            if w.key.startswith("fechamento/"):
                w.set_value("Referência sintética de teste")
        self.editar(("Confirmei no modelo", True))
        caso = self.editar(("O responsável", True))
        self.assertEqual(caso["situacao"], "ATENDE")
        self.assertAlmostEqual(caso["equilibrio_elu"]["critico"]["limite_kN"], 120000 / 3250.01)
        for troca in (("Unidade dos momentos", "kgf·m"), (FATOR_KGF, 9.80665), ("Unidade dos momentos", "kN·m")):
            convertido = self.editar(troca)
            for k in ("entrada_mm_MPa_kNm_kN", "equilibrio_elu", "situacao", "momentos_ELS_kNm",
                      "flecha_por_momentos", "referencias_fechamento", "pendente"):
                self.assertEqual(convertido[k], caso[k], k)
            if troca[0] == FATOR_KGF:
                self.assertEqual(self.abrir(convertido), convertido)
        for alteracao in (("Cortante máximo", 36.91), ("Unidade dos momentos", "kgf·m")):
            d = self.editar(alteracao)
            self.assertTrue(d["equilibrio_elu"]["exige_justificativa"])
            self.assertNotEqual(d["situacao"], "ATENDE")


class Ordenadas0810(unittest.TestCase):
    def test_ordenada_do_pico_independe_da_exibicao(self):
        for unidade, fator in (("kN·m", 1.), ("kgf·m", .01), ("kgf·m", .00980665)):
            dados = ({}, 6500., 1500., 3250., 5000., 120., unidade, fator)
            validar_ordenada("MCL", 3250., 120.0004, *dados)
            with self.assertRaises(ValueError):
                validar_ordenada("MCL", 3250., 120.0006, *dados)


if __name__ == "__main__":
    unittest.main()
