"""Rascunhos de entrada. Testa os controles e os JSON baixados, inclusive após reimportação."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import CAMPOS_PERFIL, FASES_ELS, FATOR_KGF, VINCULO
from envoltoria import MODELO
from fechamento import COMPLETA, ESTUDO, MODO
from interface_fases import BIAP, FIXA

APP = Path(__file__).resolve().parents[1] / "app.py"
PERFIL = "Perfil de aço"
MANUAL = "Entrada manual"
CATALOGO = "W 310 × 38,7"
SERVICO = "Inserir momentos de serviço"
OBRA = "Conferir esforços da fase"
UNIDADE = "Unidade dos momentos"
CSV = "Envoltória de tensões positivas"
DIAGRAMA = MODELO + "R;0;0;0;0\nR;3250;10;0;0\nR;6500;0;0;0"


class Persistencia(unittest.TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch("streamlit.download_button", return_value=False))
        self.app = AppTest.from_file(str(APP), default_timeout=60)
        self.inicial = self.editar()

    def campo(self, prefixo):
        tipos = ("selectbox", "radio", "number_input", "text_area", "checkbox", "button")
        candidatos = [item for tipo in tipos for item in self.app.get(tipo) if item.label.startswith(prefixo)]
        self.assertEqual(len(candidatos), 1, prefixo)
        return candidatos[0]

    def editar(self, *pares):
        for nome, valor in pares:
            self.campo(nome).set_value(valor)
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        d = json.loads(next(c.args[1] for c in reversed(self.baixar.call_args_list)
                            if c.args[0] == "Exportar caso em JSON"))
        self.assertEqual(d["formulario"], self.app.session_state["ultimo_formulario"])
        return d

    def abrir(self, caso):
        self.app.file_uploader[0].clear().upload("teste.json", json.dumps(caso).encode(), "application/json")
        self.editar()
        self.campo("Importar caso").click()
        return self.editar()

    def test_seis_dimensoes_e_reprovacao_do_perfil(self):
        self.editar((MODO, ESTUDO), (PERFIL, MANUAL), ("Momento positivo máximo", 210.))
        original = self.editar(*zip(CAMPOS_PERFIL, (230., 120., 120., 8., 8., 5.)))
        self.assertEqual(original["situacao"], "REPROVADO")
        self.assertIn("182,0", self.app.metric[0].value)
        catalogo = self.editar((PERFIL, CATALOGO))
        self.assertTrue(set(CAMPOS_PERFIL).isdisjoint(catalogo["formulario"]))
        self.assertEqual(self.editar((PERFIL, MANUAL)), original)
        self.assertEqual(self.editar(), original)
        self.editar(("Altura d (mm)", 245.), ("Largura da mesa superior", 140.), (PERFIL, CATALOGO))
        self.editar(("Vão da viga", 6850.))
        novo = self.editar((PERFIL, MANUAL))
        self.assertEqual([novo["formulario"][k] for k in CAMPOS_PERFIL], [245., 120., 140., 8., 8., 5.])

    def test_duas_mesas_ao_colar_e_apagar_csv_e_reativar_o_servico(self):
        self.editar(("Eixo a eixo até a viga • esquerdo", 650.), ("Eixo a eixo até a viga • direito", 650.),
                    (SERVICO, True))
        inicial = self.editar(*zip(FASES_ELS, (230., 10., 25.)))
        falhas = [v for v in inicial["verificações"] if "Tensão de serviço" in v["Verificação"]]
        self.assertEqual([v["Resultado"] for v in falhas], ["Não atende", "Não atende"])
        self.assertEqual(inicial["momentos_ELS_kNm"], [230., 10., 25.])
        csv = self.editar((CSV, DIAGRAMA))
        self.assertTrue(csv["envoltoria_tensoes"])
        self.assertFalse(csv["momentos_ELS_kNm"])
        self.assertFalse(any(tag+"kN·m" in csv["formulario"] for tag in FASES_ELS))
        fora = self.editar((SERVICO, False))
        self.assertFalse(fora["envoltoria_tensoes_csv"])
        self.assertFalse(fora["momentos_ELS_kNm"])
        self.editar((VINCULO, FIXA))
        self.assertFalse(self.editar((SERVICO, True))["envoltoria_tensoes_csv"])
        self.editar((VINCULO, BIAP))
        self.assertEqual(self.editar((SERVICO, True)), csv)
        self.assertEqual(self.editar((CSV, "")), inicial)
        self.editar((SERVICO, False))
        self.assertEqual(self.editar((SERVICO, True)), inicial)
        self.assertEqual(self.abrir(inicial), inicial)

    def test_ultima_edicao_e_unidade_de_origem_por_vinculo(self):
        self.editar((SERVICO, True))
        self.editar((FASES_ELS[0], 43.71), (FASES_ELS[1], 10.), (SERVICO, False), (UNIDADE, "kgf·m"))
        self.editar((FATOR_KGF, 9.80665), (VINCULO, FIXA))
        self.editar((SERVICO, True), ("Momento negativo • apoio esquerdo", 11000.))
        self.assertIsNone(self.campo(FASES_ELS[0]).value)
        self.editar((FASES_ELS[0], 1000.), ("ELS pré-cura no apoio esquerdo", 100.),
                    ("ELS pós-cura no apoio esquerdo", -200.))
        self.editar((SERVICO, False))
        self.editar((VINCULO, BIAP))
        volta = self.editar((SERVICO, True))
        self.assertEqual(volta["momentos_ELS_kNm"], [43.71, 10., 0.])
        self.assertAlmostEqual(volta["formulario"][FASES_ELS[0]+"kgf·m"], 43710./9.80665)
        self.editar((UNIDADE, "kN·m"), (VINCULO, FIXA))
        dados = self.editar((SERVICO, True))["formulario"]
        self.assertAlmostEqual(dados["final/servico/"+FASES_ELS[0]+"/kN·m"], 9.80665)
        self.assertIsNone(dados["final/servico/"+FASES_ELS[1]+"/kN·m"])
        self.assertAlmostEqual(dados["els/apoio/esquerdo/pre/kN·m"], .980665)
        self.assertAlmostEqual(dados["els/apoio/esquerdo/pos/kN·m"], -1.96133)

    def test_projeto_recusado_preserva_rascunhos_e_projeto_aceito_os_descarta(self):
        self.editar((PERFIL, MANUAL), (SERVICO, True))
        manual = self.editar(("Altura d (mm)", 380.), (FASES_ELS[0], 200.))
        self.assertEqual(self.abrir(manual), manual)
        oculto = self.editar((PERFIL, CATALOGO), (SERVICO, False))
        for rejeitado in (dict(oculto, envoltoria_tensoes_csv=DIAGRAMA),
                          dict(oculto, formulario={**oculto["formulario"], CAMPOS_PERFIL[0]: 420.})):
            self.assertEqual(self.abrir(rejeitado), oculto)
            self.assertTrue(any("preservado" in x.value for x in self.app.error))
        self.assertEqual(self.editar((PERFIL, MANUAL), (SERVICO, True)), manual)
        self.editar((CSV, DIAGRAMA))
        self.editar((PERFIL, CATALOGO), (SERVICO, False))
        self.assertEqual(self.abrir(self.inicial), self.inicial)
        novo = self.editar((PERFIL, MANUAL), (SERVICO, True))
        self.assertEqual(novo["formulario"][CAMPOS_PERFIL[0]], 310.)
        self.assertEqual(novo["momentos_ELS_kNm"], [0., 0., 0.])
        self.assertFalse(novo["envoltoria_tensoes_csv"])

    def test_recuperar_valores_nao_reativa_aceites(self):
        self.editar((SERVICO, True), (PERFIL, MANUAL))
        ok = self.editar(("Confirmei que não há", True), ("Confirmei que os momentos", True))
        self.assertTrue(ok["escopo_zeros_els"])
        self.assertTrue(ok["escopo_sem_secoes_criticas"])
        self.assertEqual(self.abrir(ok), ok)
        self.editar((SERVICO, False))
        volta = self.editar((SERVICO, True))
        self.assertIsNone(volta["escopo_zeros_els"])
        self.assertFalse(volta["formulario"]["fechamento/els_zeros"])
        self.assertTrue(volta["escopo_sem_secoes_criticas"])
        self.editar((PERFIL, CATALOGO))
        self.assertIsNone(self.editar((PERFIL, MANUAL))["escopo_sem_secoes_criticas"])

    def test_concretagem_recupera_esforcos_sem_reaproveitar_mrd(self):
        self.editar(("Trechos a verificar • momento positivo", 2), ("Construção • momento positivo", 71.2))
        self.editar(("Condição de estabilidade • Construção", "MRd do perfil verificado no projeto"),
                    ("Construção • momento positivo • trecho 2", 44.8), ("Construção • momento negativo", 0.))
        self.editar(("MRd do aço incluindo", 90.))
        oculto = self.editar(("Construção • máximo", 53.), (OBRA, False))
        self.assertFalse(any(k.startswith("obra/") for k in oculto["formulario"]))
        self.editar((UNIDADE, "kgf·m"))
        volta = self.editar((OBRA, True))["formulario"]
        self.assertEqual(volta["obra/positivo/n"], 2)
        self.assertEqual(volta["obra/positivo/0/msd/kgf·m"], 7120.)
        self.assertEqual(volta["obra/positivo/1/msd/kgf·m"], 4480.)
        self.assertEqual(volta["obra/negativo/0/msd/kgf·m"], 0.)
        self.assertEqual(volta["obra/vsd"], 53.)
        self.assertNotIn("obra/positivo/0/mrd/kgf·m", volta)
        self.assertEqual(volta["obra/positivo/0/estabilidade"], "Selecionar condição")

    def test_laco_mantem_os_tres_studs_e_a_reprovacao_ao_voltar_do_estudo(self):
        self.editar(("Lado esquerdo", "Borda livre"), ("Pino alinhado", True), ("Nervuras em relação", "Paralelas"))
        antes = self.editar(("Espaçamento longitudinal", 150.), ("Studs abrangidos", 3),
                            ("Área resistente efetiva", 100.), ("Diâmetro da barra do laço", 10.),
                            ("Topo do stud até", 28.))
        laco = antes["borda"]["laco"]
        self.assertEqual(laco["pinos"], 3)
        self.assertAlmostEqual(laco["TSd_kN"], 114.82913848)
        self.assertAlmostEqual(laco["TRd_kN"], 43.47826087)
        self.assertEqual(laco["area_sugerida_mm2"], 264.11)
        estudo = self.editar((MODO, ESTUDO))
        self.assertFalse(any(campo.endswith("_laco") for campo in estudo["formulario"]))
        depois = self.editar((MODO, COMPLETA))
        self.assertEqual(depois["borda"]["laco"], laco)
        self.assertEqual(depois["situacao"], "REPROVADO")
        self.assertEqual(self.abrir(depois), depois)

    def test_lado_da_laje_mantem_distancia_e_reprovacao(self):
        eixo = "Eixo a eixo até a viga • esquerdo (mm)"
        lado = "Lado esquerdo"
        inicial = self.editar((MODO, ESTUDO), (eixo, 400.), ("Momento positivo máximo", 310.),
                              ("Cortante máximo de cálculo", 180.))
        self.assertAlmostEqual(inicial["utilização_ELU_viga"], 1.01013572855)
        self.assertEqual(inicial["situacao"], "REPROVADO")
        self.assertEqual(self.abrir(inicial), inicial)
        self.assertNotIn(eixo, self.editar((lado, "Borda livre"))["formulario"])
        self.assertEqual(self.editar((lado, "Viga vizinha")), inicial)
        self.editar((lado, "Viga vizinha e borda"))
        self.editar(("Eixo até a borda • esquerdo", 125.), (lado, "Viga vizinha"))
        ambos = self.editar((lado, "Viga vizinha e borda"))["formulario"]
        self.assertEqual(ambos["Eixo até a borda • esquerdo (mm)"], 125.)
        self.assertEqual(ambos[eixo], 400.)
        self.assertEqual(ambos["Eixo a eixo até a viga • direito (mm)"], 1625.)

    def test_desvio_e_espacamento_nao_perdem_falhas_nem_misturam_grupos(self):
        posicao = "Posição do stud dentro"
        grupo = "Pinos por estação transversal"
        self.editar((MODO, ESTUDO), (posicao, "Deslocado do centro"))
        deslocado = self.editar(("Desvio do eixo do stud", 35.))
        self.assertEqual(deslocado["resistencia_pino"]["Rp_interacao"], .60)
        centrado = self.editar((posicao, "Centrado"))
        self.assertEqual(centrado["resistencia_pino"]["Rp_interacao"], .75)
        self.assertEqual(self.editar((posicao, "Deslocado do centro")), deslocado)
        self.editar((posicao, "Centrado"), (grupo, 2))
        dois = self.editar(("Espaçamento transversal eixo a eixo", 60.))
        self.assertTrue(any(v["Verificação"] == "Espaçamento transversal mínimo" and
                            v["Resultado"] == "Não atende" for v in dois["verificações"]))
        self.editar((grupo, 1))
        self.assertEqual(self.editar((grupo, 2)), dois)
        self.editar((grupo, 1))
        tres = self.editar((grupo, 3))
        self.assertEqual(tres["formulario"]["Espaçamento transversal eixo a eixo (mm)"], 80.)
        self.editar((grupo, 1))
        self.assertEqual(self.editar((grupo, 2)), dois)

    def test_posicao_do_pico_e_secoes_por_vao_vinculo_e_unidade(self):
        meio = "Momento máximo no meio"
        carga = "Há cargas concentradas"
        pos = "Distância do apoio esquerdo a M máximo"
        self.editar(("Pinos por estação transversal", 2), (meio, False), ("Momento positivo máximo", 220.))
        pico = self.editar((pos, 1250.))
        self.editar((meio, True))
        self.assertEqual(self.editar((meio, False)), pico)
        self.editar((carga, True))
        secoes = self.editar(("Seção 1 • x", 1300.), ("Seção 1 • momento", 210.))
        oculto = self.editar((carga, False))
        self.assertNotIn("mcrit0kN·m", oculto["formulario"])
        self.assertEqual(self.editar((carga, True)), secoes)
        self.editar((carga, False), (UNIDADE, "kgf·m"))
        self.editar((VINCULO, FIXA))
        outra = self.editar((carga, True))["formulario"]
        self.assertIsNone(outra["final/crit/0/x"])
        self.assertIsNone(outra["final/crit/0/m/kgf·m"])
        self.editar((VINCULO, BIAP))
        convertido = self.editar((carga, True))
        self.assertEqual(convertido["formulario"]["mcrit0kgf·m"], 21000.)
        self.assertEqual(convertido["verificações"], secoes["verificações"])
        self.editar((meio, True), (carga, False))
        self.editar(("Vão da viga", 8000.))
        self.editar((meio, False), (carga, True))
        self.assertEqual(self.campo(pos).value, 4000.)
        self.assertEqual(self.campo("Seção 1 • x").value, 2000.)
