"""A07 a A10 • encaixe, soldagem pelo deck e origem do módulo secante."""
from dataclasses import replace
import json
from math import sqrt
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil, verifica
from catalogos import perfil_catalogo
from equacoes import avaliar
from materiais import EC_AGREGADO, EC_PROJETO, modulo_secante, verificar_pino
from test_memorias_082 import blocos


APP = Path(__file__).resolve().parents[1] / "app.py"
CISER = "CISER • linha 177 / SD"
OCUPACAO = "Ocupação transversal pelos fustes"


def base(**opcoes):
    c = Caso(perfil_catalogo("W 310 × 38,7"), 6500., 345., 30., 27000., 50., 110.,
             812.5, 812.5, 134., False, 19., 450., 95., 105., 10., 1, 57.5,
             305., 100., 0., True, None, 5., 10., 3250., True, exige_completa=True)
    return replace(c, **opcoes)


class Materiais(TestCase):
    def test_a07_pino_sobre_a_alma_e_perfis_estreitos(self):
        for largura in (18.,19.,20.):
            p = Perfil.soldado(180,180,largura,5,18,5)
            for paralelo in (False,True):
                c = base(perfil=p, paralelo=paralelo, emh=0 if paralelo else 57.5)
                r = verifica(c)
                sol,res = next((s,d) for n,s,d,*_ in r["checks"] if n == OCUPACAO)
                self.assertEqual((sol,res), (19.,largura))
                self.assertFalse(any(n.startswith("Espaçamento transversal") for n,*_ in r["checks"]))

    def test_a07_desvio_do_grupo_na_mesa_e_equacao(self):
        for n,desvio in ((1,73.5),(2,33.5)):
            c = base(pinos_linha=n, sobre_alma=False, afast_transv=80., desvio_mesa=desvio,
                     paralelo=True, emh=0., fundo_livre=160., topo_livre=160.)
            r = verifica(c)
            self.assertIn((OCUPACAO,166.,165.,"mm","Geometria da mesa"),r["checks"])
            b = blocos(c,r,r["checks"],{},"Completa")
            dados = [v for k,v in b if k == "criterio" and v[0]==OCUPACAO]
            self.assertEqual(len(dados),1)
            _,_,expr,lim,valores,sol,res,_ = dados[0]
            self.assertEqual((avaliar(expr,valores),avaliar(lim,valores)),(sol,res))
        for desvio in (-1.,float('nan')):
            with self.assertRaisesRegex(ValueError,"desvio"):
                verifica(base(desvio_mesa=desvio))

    def test_a08_limite_estrito_do_boletim_somente_hard(self):
        for tf in (4.9,7.60,7.62):
            self.assertEqual(verificar_pino("HARD",450,tf)[1][0],"solda_hard")
        self.assertEqual(verificar_pino("HARD",450,7.621),(None,None))
        self.assertIsNone(verificar_pino(CISER,420,4.9)[0])
        self.assertNotEqual(verificar_pino(CISER,420,4.9)[1][0],"solda_hard")

    def test_a09_material_fora_da_especificacao(self):
        for fu in (350.,400.,419.99):
            self.assertIn("A.5.2",verificar_pino(CISER,fu,9.7)[0])
        for fu in (420.,450.):
            self.assertIsNone(verificar_pino(CISER,fu,9.7)[0])

    def test_a10_limites_concreto_e_fatores(self):
        for fck in (19.99,50.01,60.,float("nan")):
            with self.assertRaisesRegex(ValueError,"20 a 50"):
                verifica(base(fck=fck))
            with self.assertRaises(ValueError):
                modulo_secante(fck,"Calcário")
        for fck in (20.,30.,50.):
            for rocha,alfa in (("Granito ou gnaisse",1.), ("Calcário",.9), ("Arenito",.7),
                               ("Basalto ou diabásio",1.2)):
                ec = modulo_secante(fck,rocha)
                self.assertAlmostEqual(ec,4760*alfa*sqrt(fck))
                verifica(base(fck=fck,ec=ec))


class InterfaceMateriais(TestCase):
    def setUp(self):
        self.saida = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.a = AppTest.from_file(str(APP),default_timeout=45)
        self.inicial = self.editar()

    def campo(self,prefixo):
        return next(w for tipo in ("selectbox","checkbox","number_input","button")
                    for w in self.a.get(tipo) if w.label.startswith(prefixo))

    def editar(self,*pares):
        for k,v in pares:
            self.campo(k).set_value(v)
        self.saida.reset_mock()
        self.a.run()
        self.assertFalse(self.a.exception)
        return json.loads(next(c.args[1] for c in self.saida.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def reabrir(self,d):
        self.a.file_uploader[0].upload("viga.json",json.dumps(d).encode(),"application/json")
        self.editar()
        self.campo("Importar caso").click()
        saida = self.editar()
        self.assertFalse(any("preservado" in e.value for e in self.a.error))
        return saida

    def test_a07_ocupacao_sem_ativar_folgas(self):
        self.editar(("Perfil de aço","Entrada manual"),("Pino alinhado",True))
        d = self.editar(("Altura d (mm)",180.),("Largura da mesa inferior",180.),
                        ("Largura da mesa superior",18.),("Espessura da mesa inferior",5.),
                        ("Espessura da mesa superior",18.),("Espessura da alma",5.),
                        ("Momento positivo máximo",5.),("Cortante máximo de cálculo",10.))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual(next(l["Resultado"] for l in d["verificações"]
                              if l["Verificação"]==OCUPACAO),"Não atende")

    def test_a08_a09_alertas_especificos_na_tela(self):
        d=self.editar(("Perfil de aço","W 150 × 13,0"),("Pino alinhado",True))
        self.assertTrue(any("7,62" in x.value for x in self.a.warning))
        self.assertTrue(any("solda hard" in s for s in d["verificacoes_externas_pendentes"]))
        self.editar(("Fornecedor",CISER))
        d=self.editar(("fu do pino",400.))
        self.assertTrue(any("A.5.2" in s for s in d["verificacoes_externas_pendentes"]))
        self.assertFalse(any("HARD" in x.value for x in self.a.warning))
        self.assertIn("resistencia_pino",d)
        d=self.editar(("fu do pino",420.))
        self.assertFalse(any("A.5.2" in s for s in d["verificacoes_externas_pendentes"]))

    def test_a10_ec_projeto_agregado_e_recalculo(self):
        d=self.editar(("fck (MPa)",20.),("Steel deck","Metform • MF 50"),
                      ("Eixo a eixo até a viga • esquerdo",1030.),("Eixo a eixo até a viga • direito",1030.))
        self.assertTrue(any("Ec de 27.000" in w.value for w in self.a.warning))
        self.assertTrue(any("origem do ec" in s for s in d["verificacoes_externas_pendentes"]))
        self.assertAlmostEqual(d["resistencia_pino"]["QRd_interacao_kN"],76.553,delta=.001)
        d=self.editar(("Origem do módulo",EC_AGREGADO))
        self.assertAlmostEqual(d["materiais"]["ec_MPa"],4760*sqrt(20))
        self.assertAlmostEqual(d["resistencia_pino"]["QRd_interacao_kN"],74.,delta=.01)
        self.assertFalse(any("origem do ec" in s for s in d["verificacoes_externas_pendentes"]))
        d=self.editar(("Agregado graúdo","Arenito"))
        self.assertAlmostEqual(d["resistencia_pino"]["QRd_interacao_kN"],61.913,delta=.001)
        d=self.editar(("fck (MPa)",35.))
        self.assertAlmostEqual(d["entrada_mm_MPa_kNm_kN"]["ec"],4760*.7*sqrt(35))
        self.assertEqual(d,self.reabrir(d))

    def test_a10_legado_preserva_ec_informado(self):
        anterior=self.inicial
        anterior["versão"]="0.8.4"
        anterior["formulario"].pop("concreto/origem_ec")
        anterior["formulario"]["Módulo do concreto Ec (MPa)"]=24123.
        d=self.reabrir(anterior)
        self.assertEqual(d["formulario"]["concreto/origem_ec"],EC_PROJETO)
        self.assertEqual(d["entrada_mm_MPa_kNm_kN"]["ec"],24123.)
        self.assertEqual(d["materiais"]["ec_MPa"],24123.)

    def test_a10_troca_de_fck_exige_nova_origem_e_troca_de_modo_preserva_edicao(self):
        self.editar(("Módulo do concreto Ec",24777.))
        origem=next(w for w in self.a.text_input if w.label.startswith("Origem do Ec"))
        origem.set_value("Teste do concreto C30")
        d=self.editar()
        self.assertFalse(any("origem do ec" in s for s in d["verificacoes_externas_pendentes"]))
        d=self.editar(("fck (MPa)",25.))
        self.assertTrue(any("origem do ec" in s for s in d["verificacoes_externas_pendentes"]))
        self.editar(("Origem do módulo",EC_AGREGADO))
        auto=self.editar(("Agregado graúdo","Arenito"))
        self.assertNotIn("Módulo do concreto Ec (MPa)",auto["formulario"])
        manual=self.editar(("Origem do módulo",EC_PROJETO))
        self.assertEqual(manual["materiais"]["ec_MPa"],24777.)
        self.assertNotIn("concreto/agregado",manual["formulario"])
        novo=self.editar(("Origem do módulo",EC_AGREGADO))
        self.assertEqual(auto["materiais"],novo["materiais"])
