"""Vínculo entre o cálculo atual e o aceite de parcelas raras nulas."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

SEM = "Confirmei que não há"
ZERO = "Confirmei que os momentos"
CHAVE = "fechamento/els_zeros"


class Aceites(TestCase):
    def setUp(self):
        self.saida = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=50)
        self.mudar()
        self.mudar(("Identificação", "AUD-01"), ("Especificação", "Fictício"),
                   ("Nervuras em", "Paralelas"), ("A envoltória", "Não"),
                   ("Condição cons", "Escorada conforme L.1.1.2 g"),
                   ("Construção • momento positivo", 0.), ("Construção • momento negativo", 0.),
                   ("Construção • máximo", 0.), ("Inserir momentos", True), ("Conferir flecha (ELS)", True))
        self.mudar(("Espaçamento long", 125.), ("Pós-cura de curta", 50.),
                   ("M de carga uniforme em todo o vão · Pós-cura de curta", 50.), (SEM, True))

    def campo(self, rotulo):
        tipos = ("number_input", "selectbox", "checkbox", "radio", "text_input", "text_area", "button")
        opcoes = [w for tipo in tipos for w in self.tela.get(tipo) if w.label.startswith(rotulo)]
        self.assertEqual(len(opcoes),1,rotulo)
        return opcoes[0]

    def mudar(self,*dados):
        for rotulo,valor in dados:
            self.campo(rotulo).set_value(valor)
        self.saida.reset_mock()
        self.tela.run()
        self.assertFalse(self.tela.exception)
        return json.loads(next(c.args[1] for c in self.saida.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def fechar(self):
        for item in self.tela.text_input:
            if item.key.startswith("fechamento/"):
                item.set_value("Referência fictícia para ensaio")
        self.mudar(("Confirmei no modelo que os dados",True))
        return self.mudar(("O responsável conferiu",True))

    def abrir(self, caso):
        self.tela.file_uploader[0].clear().upload("caso.json",json.dumps(caso).encode(),"application/json")
        self.mudar()
        self.campo("Importar caso").click()
        d = self.mudar()
        self.assertFalse(any("anterior foi preservado" in e.value for e in self.tela.error))
        return d

    def pendente(self,d):
        self.assertFalse(self.campo(ZERO).value)
        self.assertFalse(d["formulario"][CHAVE])
        self.assertIsNone(d["escopo_zeros_els"])
        self.assertTrue(any("combinação rara" in item for item in d["pendente"]))
        self.assertNotEqual(d["situacao"],"ATENDE")

    def aceitar_zeros(self):
        self.pendente(self.mudar(("Pós-cura de curta",0.)))
        self.mudar((ZERO,True))
        d = self.fechar()
        self.assertEqual(d["situacao"],"ATENDE")
        self.assertTrue(d["escopo_zeros_els"])
        return d

    def test_troca_de_viga_nao_herda_zeros(self):
        self.aceitar_zeros()
        self.pendente(self.mudar(("Vão da viga",6800.), ("Identificação","AUD-02"),
                                 ("Momento positivo máximo",130.)))
        self.mudar((SEM,True))
        self.pendente(self.fechar())
        for campo,valor in (("Identificação","AUD-03"), ("Momento positivo máximo",135.),
                            ("Vão da viga",6900.), ("Construção • máximo",10.)):
            self.assertTrue(self.mudar((ZERO,True))["escopo_zeros_els"])
            self.pendente(self.mudar((campo,valor)))

    def test_json_unidades_versao_e_vinculo(self):
        base = self.aceitar_zeros()
        self.assertEqual(base,self.abrir(base))
        for campo,valor in (("Unidade dos momentos","kgf·m"),("Conversão",9.80665),
                            ("Unidade dos momentos","kN·m")):
            atual = self.mudar((campo,valor))
            self.assertEqual(atual["escopo_zeros_els"],base["escopo_zeros_els"])
            self.assertEqual(atual["situacao"],"ATENDE")
        self.mudar(("Vínculos",self.campo("Vínculos").options[1]))
        self.pendente(self.mudar(("Vínculos","Biapoiada")))
        for mudanca in ({"versão":"0.8.8"},{"escopo_zeros_els":None},
                        {"formulario":{**base["formulario"],"msdkN·m":121.}}):
            self.pendente(self.abrir({**base,**mudanca}))

    def test_massa_pendente_independe_do_recuo(self):
        self.mudar(("Nervuras em","Perpendiculares"), ("Vão da viga",10000.),
                   ("Pinos por estação",2), ("fy do perfil",250.), ("Primeira estação",400.))
        self.mudar(("Verificar a armadura de costura",True),(SEM,True))
        self.mudar(("Massa específica",2900.))
        for recuo in (400.,100.):
            self.mudar(("Primeira estação",recuo))
            d = self.fechar()
            self.assertEqual(d["situacao"],"PENDENTE")
            self.assertTrue(any("massa específica" in aviso for aviso in d["pendente"]))
            self.assertIsNone(d["costura"])
            self.assertEqual(d["costura_externa"],recuo==400.)
            self.assertFalse(self.tela.success)
        self.mudar(("Primeira estação",400.),("Massa específica",2800.))
        self.assertEqual(self.fechar()["situacao"],"ATENDE")
