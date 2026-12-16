"""Integração das declarações ELU, do dimensionamento em estudo e da leitura de eₘₕ."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from fechamento import ESTUDO
from interacao import MODELO_CORTE

LOTE = MODELO_CORTE + "Novo;0;4120;8230;90;50"
CAMPO = "final/sem_secoes_criticas"
ROTULO = "Confirmei que não há"
ESCOPO = "escopo_sem_secoes_criticas"


class Escopo(unittest.TestCase):
    def setUp(self):
        self.botao = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.at = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=45)
        self.rodar()

    def campo(self, prefixo):
        lista = [w for tipo in ("text_input","number_input","text_area","radio","checkbox","selectbox","button")
                 for w in self.at.get(tipo) if w.label.startswith(prefixo)]
        self.assertEqual(len(lista), 1, prefixo)
        return lista[0]

    def rodar(self,*itens):
        for nome,valor in itens:
            self.campo(nome).set_value(valor)
        self.botao.reset_mock()
        self.at.run()
        self.assertFalse(self.at.exception)
        return json.loads(next(b.args[1] for b in self.botao.call_args_list if b.args[0]=="Exportar caso em JSON"))

    def importar(self, caso):
        self.at.file_uploader[0].clear().upload("sintetico.json", json.dumps(caso).encode(), "application/json")
        self.rodar()
        self.campo("Importar caso").click()
        novo = self.rodar()
        self.assertFalse(any("preservado" in e.value for e in self.at.error))
        return novo

    def fechar(self):
        for w in self.at.text_input:
            if w.key.startswith("fechamento/"):
                w.set_value("Ensaio sintético de interface")
        self.rodar(("Confirmei no modelo",True))
        return self.rodar(("O responsável conferiu",True))

    def preparar(self):
        self.rodar(("Identificação","Ensaio de seções 07"),("Especificação","Ensaio 7.1"),
                   ("Vão da viga",8230.),("Momento positivo máximo",103.11),("A envoltória","Não"),
                   ("Construção • momento positivo",0.),("Construção • momento negativo",0.),
                   ("Construção • máximo",0.), ("Condição construtiva","Escorada conforme L.1.1.2 g"),
                   ("Pinos por estação",2), ("Inserir momentos",True), ("Conferir flecha (ELS)",True))
        self.rodar((ROTULO,True),("Pós-cura de curta",23.65),
                   ("M de carga uniforme em todo o vão · Pós-cura de curta",23.65))
        dados = self.fechar()
        self.assertEqual(dados["situacao"],"ATENDE")
        self.assertTrue(dados[ESCOPO])
        return dados

    def conferir_revogacao(self, dados):
        self.assertFalse(dados["formulario"][CAMPO])
        self.assertIsNone(dados[ESCOPO])
        self.assertFalse(self.campo(ROTULO).value)
        self.assertNotEqual(dados["situacao"],"ATENDE")

    def test_lote_nao_herda_aceite_mesmo_apos_renovar_registros(self):
        original = self.preparar()
        self.conferir_revogacao(self.rodar(("Regiões positivas",LOTE)))
        pendente = self.fechar()
        self.assertEqual(pendente["situacao"],"PENDENTE")
        self.assertTrue(pendente["externos_confirmados"])
        self.assertTrue(any("seções críticas" in p for p in pendente["pendente"]))
        self.conferir_revogacao(pendente)
        self.rodar((ROTULO,True))
        novo = self.fechar()
        self.assertEqual(novo["situacao"],"ATENDE")
        self.assertNotEqual(novo[ESCOPO],original[ESCOPO])
        self.assertEqual(self.importar(novo),novo)
        self.conferir_revogacao(self.rodar(("Regiões positivas","")))
        self.conferir_revogacao(self.rodar(("Regiões positivas",LOTE)))

    def test_unidades_id_esforcos_e_json_modificado(self):
        original = self.preparar()
        for nome,v in (("Unidade dos momentos","kgf·m"),("Conversão",9.80665),("Unidade dos momentos","kN·m")):
            atual = self.rodar((nome,v))
            self.assertEqual(atual[ESCOPO],original[ESCOPO])
            self.assertEqual(atual["situacao"],"ATENDE")
        for nome,v in (("Identificação","Outra viga"),("Momento positivo máximo",102.),
                       ("Vão da viga",8200.),("Perfil de aço","W 200 × 31,3")):
            self.conferir_revogacao(self.rodar((nome,v)))
            self.rodar((ROTULO,True))
        for edicao in ({"regioes_positivas_elu":LOTE},{ESCOPO:None},{"versão":"0.8.7"}):
            self.conferir_revogacao(self.importar({**original,**edicao}))

    def test_recomendacao_de_estudo_na_tela(self):
        self.rodar(("Critério de fechamento",ESTUDO), ("Nervuras em relação","Paralelas"),
                   ("Vão da viga",12000.), ("Eixo a eixo até a viga • esquerdo",1800.),
                   ("Eixo a eixo até a viga • direito",1800.),("Altura total da laje",125.),
                   ("Condição construtiva","Escorada conforme L.1.1.2 g"), ("Momento positivo máximo",320.))
        for n in (15,10,12):
            d = self.rodar(("Espaçamento longitudinal",round(6000/n,2)),("Primeira estação",round(3000/n,2)))
            t = next(w.value for w in self.at.dataframe if "Studs disponíveis" in w.value.columns)
            self.assertEqual(t["Studs disponíveis"].tolist(), [n,n])
            self.assertEqual(t["Mín. flexão + interação (pinos/lado)"].tolist(),[12,12])
            self.assertEqual([q["n_estudo"] for q in d["interacao_trechos"]],[12,12])
            self.assertNotEqual(d["situacao"],"ATENDE")

    def test_folga_proxima_do_limiar(self):
        self.rodar(("Largura da nervura bF","Calcular pelas cotas do trapézio"))
        self.rodar(("Largura livre no fundo (mm)",89.99),("Largura livre no topo (mm)",148.))
        textos = " ".join(w.value for w in self.at.markdown)
        self.assertIn("eₘₕ adotado = 49,9975 mm",textos)
        self.assertIn("bF adotada = 118,995 mm",textos)
        self.assertTrue(any("diâmetro real" in w.value for w in self.at.info))
