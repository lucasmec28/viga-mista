"""Diagnósticos por região de ELU e rascunhos de pinos e concretagem."""
from dataclasses import replace
import unittest

import test_persistencia_0811 as tela
import test_equilibrio_086 as dados
from interacao import MODELO_BINARIO, MODELO_CRITICAS, ler_lote, leituras_lote
from cortantes import cortes_lote
from catalogos import PINOS
from fechamento import situacao
from equilibrio import conferir_equilibrio
from memoria import resumo_diagrama


class Cortante(unittest.TestCase):
    def test_conflito_do_salto_nao_suprime_reprovacao(self):
        linha = "E1;0;4000;8000;500;250;"
        for flags in (["não","sim"],["sim","não"],["não","sim","sim"]):
            erros = []
            reg,vsd,saltos = ler_lote(MODELO_BINARIO+"\n".join(linha+s for s in flags),8000,pendencias=erros)
            self.assertEqual(len(reg),1)
            self.assertIn("conflitantes de binário"," ".join(erros))
            pts = leituras_lote(reg,MODELO_CRITICAS+"E1;4000;100;75",pendencias=erros)
            cortes,q,f = cortes_lote(reg,vsd,saltos,pts,602.181818)
            self.assertEqual(cortes[0]["comparado_kN"],750.)
            self.assertEqual(situacao(q,f+erros,[]),"REPROVADO")

    def test_mesmo_pico_com_outra_regiao(self):
        for flag,esperado in (("não",440.),("sim",130.)):
            outra = "não" if flag=="sim" else "sim"
            csv = MODELO_BINARIO+f"X;0;500;6500;220;130;{flag}\nX;0;500;6000;50;130;{outra}"
            erros = []
            reg,v,b = ler_lote(csv,6500,pendencias=erros)
            self.assertTrue(erros)
            cortes,q,f = cortes_lote(reg,v,b,[],338.35)
            self.assertEqual(cortes[0]["comparado_kN"],esperado)
            self.assertEqual(cortes[0]["picos_com_binario_mm"],[500.])

    def test_cortante_superior_gera_aviso_sem_reduzir_solicitacao(self):
        t = dados.TramoContinuo()
        t.setUp()
        for v in (99.,100.,100.0005,180.):
            c = replace(t.c,vao=8000.,nulo_esq=2000.,x_max=4000.,nulo_dir=6000.,msd=50.,vsd=v)
            eq = conferir_equilibrio(c,dados.apoios(150.,150.))
            d = eq["diagrama"]
            self.assertEqual(eq["bloqueia"],v<100.)
            self.assertEqual(d["v_min_kN"],100.)
            self.assertEqual(eq["v_informado_kN"],v)
            self.assertEqual("supera o máximo" in resumo_diagrama(d),v==180.)


class Edicao(unittest.TestCase):
    def setUp(self):
        self.t = tela.Persistencia()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()
        self.editar = self.t.editar

    def test_pino_sobre_alma_e_fu_por_fornecedor(self):
        origem = self.editar(("Perfil de aço","W 250 × 22,3"),("Vão da",8400.),
            ("Momento positivo máximo",75.),("Cortante máximo",48.),("Pino alinhado",True))
        self.assertEqual(origem["situacao"],"PENDENTE")
        oculto = self.editar(("Pinos por estação",2))
        self.assertNotIn("Pino alinhado diretamente sobre a alma",oculto["formulario"])
        self.assertEqual(self.editar(("Pinos por estação",1)),origem)
        ciser = next(x for x in PINOS if x.startswith("CISER"))
        self.editar(("Fornecedor",ciser))
        fu = "fu do pino certificado (MPa)"
        self.editar((fu,432.))
        outro = self.editar(("Fornecedor","HARD"))
        self.assertNotIn(fu,outro["formulario"])
        self.assertEqual(self.editar(("Fornecedor",ciser))["formulario"][fu],432.)
        self.t.abrir(outro)
        self.assertIsNone(self.editar(("Fornecedor",ciser))["formulario"][fu])

    def test_trechos_obra_por_sinal_e_unidade(self):
        p,n = ("Trechos a verificar • momento "+s for s in ("positivo","negativo"))
        self.editar((p,3),(n,2))
        self.editar(("Construção • momento positivo • trecho 2",68.45),
                    ("Construção • momento positivo • trecho 3",27.),
                    ("Construção • momento negativo • trecho 2",34.))
        oculto = self.editar((p,1),(n,1))
        self.assertNotIn("obra/positivo/1/msd/kN·m",oculto["formulario"])
        self.editar((tela.UNIDADE,"kgf·m"))
        f = self.editar((n,2),(p,2))["formulario"]
        self.assertAlmostEqual(f["obra/positivo/1/msd/kgf·m"],6845.)
        self.assertAlmostEqual(f["obra/negativo/1/msd/kgf·m"],3400.)
        self.assertEqual(f["obra/positivo/1/estabilidade"],"Selecionar condição")
        self.assertAlmostEqual(self.editar((p,3))["formulario"]["obra/positivo/2/msd/kgf·m"],2700.)
