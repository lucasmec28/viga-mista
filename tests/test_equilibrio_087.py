"""C01 e C02. Leituras assinadas nas contenções e nas metades de Lb."""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import json
import unittest

from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil
from equilibrio import conferir_cortante_obra, conferir_equilibrio
from fases import CONTINUA, DIST_MCR, DIST_SIMPL, TRACIONADA, resistencia_aco
from interface_fases import resultados_apoio, validar_diagrama_apoio


class CargaUniforme(unittest.TestCase):
    def setUp(self):
        self.c = Caso(Perfil.soldado(400,160,160,12,12,8),12000,345,30,30000,50,135,1500,
                      1500,130,True,19,420,105,110,20,1,0,90,45,0,True,None,
                      85,113.334,6000,False,3000,9000,False,True)
        self.aco = resistencia_aco(self.c.perfil,"Entrada manual",345,TRACIONADA,lb=4800,
                                   m1=-255,m2=71.4,mcl=-37.4)
        self.a = {"esquerdo":dict(msd=255,mista=dict(metodo=DIST_SIMPL,uniforme=True)),
                  "direito":dict(msd=255,titulo="Apoio direito",aco=self.aco)}

    def test_apoio_livre_na_mesma_combinacao(self):
        # M(x) = 85 − (340/36) (x−6)² com x em m. M(7,2) = 71,4 e M(9,6) = −37,4.
        d = conferir_equilibrio(self.c,self.a)
        self.assertFalse(d["bloqueia"])
        self.assertEqual(d,json.loads(json.dumps(d,allow_nan=False)))
        checks,_ = resultados_apoio(self.c,{},"Entrada manual","direito",self.a["direito"],self.a)
        self.assertAlmostEqual(checks[0][2],252.545754,6)
        self.assertGreater(checks[0][1],checks[0][2])
        self.aco["mcl"] = -3.4
        d = conferir_equilibrio(self.c,self.a)
        self.assertTrue(d["bloqueia"])
        self.assertFalse(d["exige_justificativa"])
        self.assertIn("MCL em x = 9600 mm",d["mensagem"])
        self.assertIn("-37,4 kN·m",d["mensagem"])
        with self.assertRaisesRegex(ValueError,"MCL.*-37,4 kN"):
            resultados_apoio(self.c,{},"Entrada manual","direito",self.a["direito"],self.a)

    def test_sem_inferencia_por_simetria_ou_dados_parciais(self):
        self.aco["mcl"] = -3.4
        for esquerdo in (dict(msd=255),dict(msd=255,mista=dict(metodo=DIST_SIMPL,uniforme=False)),
                         dict(msd=255,mista=dict(metodo=DIST_MCR,uniforme=True)),
                         dict(msd=None,mista=dict(metodo=DIST_SIMPL,uniforme=True))):
            self.a["esquerdo"] = esquerdo
            self.assertIsNone(conferir_equilibrio(self.c,self.a)["diagrama"])
            validar_diagrama_apoio(self.c,"direito",self.aco,self.a)

    def test_extremos_diferentes_e_espelho(self):
        # M(x) = 100 − 25 (x−3,5)², L = 6 m, com espelhamento.
        for lado,outro,pico,x in (("direito","esquerdo",3500,5200),("esquerdo","direito",2500,800)):
            c = replace(self.c,vao=6000,nulo_esq=pico-2000,x_max=pico,nulo_dir=pico+2000,msd=100,vsd=175)
            self.aco.pop("m_outro",None)
            self.aco.update(lb=800,m2=27.75,mcl=-10.25)
            a = {outro:dict(msd=206.25,mista=dict(metodo=DIST_SIMPL,uniforme=True)),
                 lado:dict(msd=56.25,aco=self.aco)}
            validar_diagrama_apoio(c,lado,self.aco,a)
            self.assertFalse(conferir_equilibrio(c,a)["bloqueia"])
            self.aco["m2"] = 27.
            with self.assertRaisesRegex(ValueError,f"M2 em x = {x} mm.*2775 kgf"):
                validar_diagrama_apoio(c,lado,self.aco,a,"kgf·m",.01)
            # O outro apoio governa em módulo. A leitura original está em m_outro.
            self.aco.update(lb=6000,m1=-206.25,m2=-56.25,m_outro=-206.25,mcl=93.75)
            validar_diagrama_apoio(c,lado,self.aco,a)
            self.assertFalse(conferir_equilibrio(c,a)["bloqueia"])

    def test_tolerancia_e_outras_leituras_do_mesmo_diagrama(self):
        self.aco["mcl"] = -37.4005
        self.assertFalse(conferir_equilibrio(self.c,self.a)["bloqueia"])
        self.aco["mcl"] = -37.42
        self.assertTrue(conferir_equilibrio(self.c,self.a)["bloqueia"])
        self.aco["mcl"] = -37.4
        d = conferir_equilibrio(self.c,self.a,criticas=[(5400.,80.)])
        self.assertTrue(d["bloqueia"])
        self.assertIn("Seção crítica",d["mensagem"])
        d = conferir_equilibrio(self.c,self.a,criticas=[(5400.,81.6)])
        self.assertFalse(d["bloqueia"])


class Obra(unittest.TestCase):
    def test_cada_metade_pode_governar(self):
        t = dict(metodo=TRACIONADA,lb=2000,m1=-120.,mcl=-80.,m2=80.)
        e = conferir_cortante_obra(t,100)
        self.assertEqual(e["metades"],[40.,160.])
        self.assertTrue(e["bloqueia"])
        t.update(mcl=40.)
        self.assertEqual(conferir_cortante_obra(t,160)["metades"],[160.,40.])
        self.assertFalse(conferir_cortante_obra(t,159.999)["bloqueia"])
        self.assertTrue(conferir_cortante_obra(t,159.999,.01)["bloqueia"])
        self.assertIsNone(conferir_cortante_obra(t,None))
        t.update(mcl=-120.,m2=-120.)
        self.assertFalse(conferir_cortante_obra(t,0.)["bloqueia"])

    def test_obra_no_formulario_excecao_assinada(self):
        # Não alterar o cortante do modelo. Com um binário, exigir referência
        # em fechamento. Ao editar dados, pedir a declaração novamente.
        botao=self.enterContext(patch("streamlit.download_button",return_value=False))
        tela=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40)
        def abrir(**valores):
            for chave,valor in valores.items():
                campo=next(w for tp in ("number_input","selectbox","text_input","checkbox","radio")
                           for w in tela.get(tp) if (w.key or "").startswith(chave))
                campo.set_value(valor)
            botao.reset_mock()
            tela.run()
            self.assertFalse(tela.exception)
            return json.loads(next(a.args[1] for a in botao.call_args_list if a.args[0]=="Exportar caso em JSON"))
        pos,neg="vm/0/obra/positivo/0/","vm/0/obra/negativo/0/"
        v="vm/0/obra/vsd"
        abrir()
        abrir(**{pos+"msd/":200.,neg+"msd/":280.,v:100., "vm/0/Perfil de aço":"Entrada manual",
                 "vm/0/Nervuras em":"Paralelas"})
        abrir(**{pos+"estabilidade":CONTINUA,neg+"estabilidade":TRACIONADA,
                 "vm/0/Espaçamento longitudinal":100.,"vm/0/Primeira estação":50.,
                 "vm/0/Altura d (mm)":400.,"vm/0/Largura da mesa superior":160.,
                 "vm/0/Largura da mesa inferior":160.,"vm/0/Espessura da mesa superior":12.,
                 "vm/0/Espessura da mesa inferior":12.,"vm/0/Espessura da alma":8.})
        abrir(**{neg+"lb":1500.,pos+"prova_contencao":"Exemplo sintético"})
        d=abrir(**{neg+"m2/":-280.,neg+"mcl/":200.})
        self.assertTrue(any("640 kN" in f for f in d["pendente"]))
        # Na ausência de binário, as duas metades de Lb exigem 640 kN > VRd.
        self.assertEqual(d["situacao"],"REPROVADO")
        d=abrir(**{"excecao/0/binario_obra":True})
        self.assertEqual(d["situacao"],"PENDENTE",[e for e in d["verificações"] if e["Resultado"]=="Não atende"])
        self.assertIn("binario_obra",d["excecoes_conferidas"])
        self.assertTrue(any("equilíbrio na construção" in f.lower() for f in d["verificacoes_externas_pendentes"]))
        d=abrir(**{v:101.})
        self.assertNotIn("binario_obra",d["excecoes_conferidas"])
        self.assertTrue(any("640 kN" in f for f in d["pendente"]))
        d=abrir(**{v:640.})
        self.assertFalse(any("640 kN" in f for f in d["pendente"]))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertTrue(any("cortante do aço" in f["Verificação"] and f["Resultado"]=="Não atende"
                            for f in d["verificações"]))
