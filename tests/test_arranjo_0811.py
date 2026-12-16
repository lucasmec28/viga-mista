"""Grupos inteiros de studs, malha ativa e orientações do pré-detalhamento."""
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json

from streamlit.testing.v1 import AppTest

from calculo import Caso, verifica
from catalogos import perfil_catalogo
from fechamento import situacao
from interacao import MODELO_CORTE, aviso_espaco, verificar_lote
from medidas import faixa_pino, altura_minima_laje
from test_memorias_082 import blocos, texto_memoria


def caso(**dados):
    c = Caso(perfil_catalogo("W 310 × 32,7"),6100,345,30,27000,50,120,762.5,762.5,
             134,False,19,450,100,105,10,2,57.5,305,152.5,80,False,None,
             100,90,3050,False,largura_por_vao=True,exige_completa=True,
             passo_nervuras=305,fundo_livre=134,desvio_stud=0)
    return replace(c,**dados)


class Arranjo(TestCase):
    def test_minimo_por_forca_e_por_estacoes_no_caso_e_no_lote(self):
        c = caso()
        r = verifica(c)
        self.assertAlmostEqual(r["q"],65.06984514)
        self.assertAlmostEqual(r["fhd"],1320.40909091)
        self.assertEqual(r["n_integral"],21)
        self.assertEqual(situacao(r["checks"], [], []),"REPROVADO")
        lote = verificar_lote(c,[("E2",0,2897.5,6100,90)])
        for t in r["interacao_trechos"]+lote:
            self.assertEqual((t["minimo_pinos"],t["minimo_estacoes"],t["minimo_pinos_agrupados"]),(21,11,22))
            self.assertFalse(t["atende"])
        self.assertEqual([t["limite_estacoes"] for t in lote],[9,10])  # pico no eixo
        meta = dict(interacao_trechos=r["interacao_trechos"],interacao_lote=lote,
                    interacao_lote_critico=lote[0],interacao_lote_flexao=lote[0])
        for nivel in ("Simplificada","Detalhada","Completa"):
            texto = texto_memoria(blocos(c,r,r["checks"],meta,nivel))
            self.assertIn("11 × 2 = 22",texto)
            self.assertIn("Maior déficit em E2",texto)

    def test_nervuras_saltadas_e_limite_por_espacamento(self):
        c=caso(passo=610,primeira=457.5,fy=250.)
        r=verifica(c)
        # É possível usar também as nervuras saltadas, inclusive antes de x1.
        for t in r["interacao_trechos"]:
            self.assertEqual((t["n"],t["minimo_estacoes"],t["limite_estacoes"]),(10,8,10))
        self.assertFalse(aviso_espaco(c,r["interacao_trechos"]))
        c=caso(paralelo=True,x_max=760,fy=420)
        r=verifica(c)
        self.assertEqual(r["interacao_trechos"][0]["limite_estacoes"],10)
        self.assertIn("espaçamento longitudinal mínimo",aviso_espaco(c,r["interacao_trechos"]))

    def test_estudo_com_grupo_e_flexao_insuficiente(self):
        for msd,alvo in ((100,6),(1000,None)):
            c=caso(msd=msd,exige_completa=False)
            t=verifica(c)["interacao_trechos"][0]
            self.assertEqual(t["n_estudo"],alvo)
            self.assertEqual(t["minimo_pinos_agrupados"],alvo)
            self.assertEqual(t["minimo_estacoes"],3 if alvo else None)

    def test_primeira_automatica_nao_substitui_a_lista_ativa(self):
        with self.assertRaises(ValueError):
            verifica(caso(primeira=6100))
        eixos=tuple(150+i*305 for i in range(20))
        for c in (caso(paralelo=True),caso(eixos_projeto=True)):
            a=replace(c,estacoes_reais=eixos)
            self.assertEqual(verifica(a),verifica(replace(a,primeira=6100)))
            with self.assertRaisesRegex(ValueError,"sequência"):
                verifica(replace(a,estacoes_reais=(150.,6100.)))
        with self.assertRaisesRegex(ValueError,"malha"):
            verifica(caso(estacoes_reais=eixos,primeira=6100))
        self.assertEqual(verifica(caso(estacoes_reais=eixos,primeira=6250))["posicoes"],list(eixos))

    def test_limites_decimais(self):
        self.assertEqual(faixa_pino(50,110.03,105,10.05),(90,99.98,95))
        self.assertEqual(altura_minima_laje(50,100,10.05),110.05)
        self.assertEqual(faixa_pino(59,109.01,105,10),(99,99.01,99))


class Tela(TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=45)
        self.rodar()

    def rodar(self,*aplicacoes):
        for nome,valor in aplicacoes:
            next(w for tipo in ("selectbox","number_input","radio","text_area","checkbox")
                 for w in self.app.get(tipo) if w.label.startswith(nome)).set_value(valor)
        with patch("streamlit.download_button",return_value=False) as baixar:
            self.app.run()
            self.assertFalse(self.app.exception)
            return json.loads(next(c.args[1] for c in baixar.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def test_grupo_lote_e_cobrimento(self):
        d=self.rodar(("Perfil de aço","W 310 × 32,7"),("Vão da viga",6100.),
                     ("Primeira estação",152.5),("Altura total da laje",110.03),
                     ("Cobrimento superior",10.05),("Altura do pino após",100.),
                     ("Pinos por estação",2),("Regiões positivas",MODELO_CORTE+"E2;0;2897,5;6100;90;85"))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertEqual(d["interacao_lote"][0]["limite_estacoes"],9)
        self.assertTrue(any("Maior déficit em E2" in w.value for w in self.app.warning))
        textos=" ".join(w.value for w in self.app.caption)
        for esperado in ("falta 1 estação (2 pinos)","a 99,98 mm","110,05 mm","cobrimento ≥ 10,05 mm"):
            self.assertIn(esperado,textos)
        quadro=next(w.value for w in self.app.dataframe if "Studs disponíveis" in w.value.columns)
        self.assertEqual(quadro["Mín. teórico (pinos)"].tolist(),[21]*4)
        self.assertEqual(quadro["Mín. em grupos (pinos)"].tolist(),[22]*4)

    def test_largura_insuficiente_e_detalhe_viavel(self):
        self.rodar(("Nervuras em relação","Paralelas"),("Steel deck","MBP • SD-75/795"),
                   ("Altura total da laje",135.),("Altura do pino após",115.),
                   ("Comprimento comercial",120),("Pinos por estação",2))
        self.assertTrue(any("Mudar apenas o afastamento" in w.value for w in self.app.warning))
        self.assertFalse(any("Comece com 80" in w.value for w in self.app.caption))
        self.assertFalse(any("Entre eixos transversais" in w.value for w in self.app.markdown))
        self.rodar(("Steel deck","MBP • SD-50/915"))
        self.assertTrue(any("Comece com 80" in w.value for w in self.app.caption))

    def test_lista_ativa_no_formulario(self):
        self.rodar(("Primeira estação",7000.),("Posições das estações","150;455;760;1065"))
        self.assertTrue(any("malha" in w.value for w in self.app.error))
        d=self.rodar(("Usar coordenadas de projeto",True))
        self.assertEqual(d["estações_mm"],[150,455,760,1065])
