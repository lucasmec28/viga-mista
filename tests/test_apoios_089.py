"""E01 e E02. Sentido das forças no Lb e Cb pelo diagrama confirmado."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, patch
import json

from calculo import Caso, Perfil, verifica
from equacoes import desenvolvimento
from equilibrio import conferir_cortante_obra, conferir_equilibrio
from fases import CENTRO, DIST_MCR, DIST_SIMPL, TRACIONADA, cb_uniforme_l1, resistencia_aco
from interface_fases import orientar_apoios, resultados_apoio


NOME = "Entrada manual"
P = Perfil.soldado(300,120,120,8,8,6)
BASE = Caso(P,6500,345,30,30000,50,130,1100,1100,125,True,19,450,100,105,
            20,1,53,100,50,0,True,None,80,80,4500,True,2500,6500,False,True)


class SentidoDasForcas(TestCase):
    def apoio(self,mc):
        return dict(msd=100, titulo="Esquerdo", aco=resistencia_aco(
            P,NOME,345,TRACIONADA,lb=3000,m1=-100,m2=20,mcl=mc))

    def test_zero_entre_centro_e_contencao_em_ambas_as_orientacoes(self):
        # Entre 0, 2,5 e 3 m os pontos são colineares. O MCL deve ser −40.
        espelho = replace(BASE,nulo_esq=0,nulo_dir=4000,x_max=2000)
        for c,lado,outro,medios in ((BASE,"esquerdo","direito",[5,40]),
                                    (espelho,"direito","esquerdo",[-40,-5])):
            for mc in (-5.,-40.):
                a = {lado:self.apoio(mc),outro:dict(msd=0)}
                eq = conferir_equilibrio(c,a)
                self.assertLess(eq["v_min_kN"],c.vsd)
                self.assertFalse(eq["bloqueia"])  # pode haver binário documentado
                self.assertEqual(eq["exige_justificativa"],mc == -5.)
                self.assertEqual(eq,json.loads(json.dumps(eq,allow_nan=False)))
                if mc == -5.:
                    self.assertEqual(eq["aumentos_cortante"][0]["v_medios_kN"],medios)
                    self.assertIn("MCL",eq["mensagem"])
                else:
                    _,d = resultados_apoio(c,{},NOME,lado,a[lado],a)
                    self.assertAlmostEqual(d["mrd"],96.90,2)
                    self.assertLess(d["mrd"],100.)

    def test_carga_concentrada_para_baixo_e_inversao_fora_do_lb(self):
        # V passa de 50 para 25 e 20 kN no Lb. Depois aumenta para 46,67 kN.
        a = self.apoio(-25.)
        a["aco"]["m2"] = 10.
        eq = conferir_equilibrio(BASE,{"esquerdo":a})
        self.assertFalse(eq["exige_justificativa"])
        self.assertFalse(eq["aumentos_cortante"])

    def test_metodo_sem_sentido_de_carga_declarado(self):
        d = self.apoio(-5.)
        d["aco"]["metodo"] = CENTRO
        self.assertFalse(conferir_equilibrio(BASE,{"esquerdo":d})["aumentos_cortante"])

    def test_interno_e_secao_critica(self):
        t = dict(metodo=TRACIONADA,inicio_mm=500,fim_mm=3500,
                 momento_inicio_kNm=-80,momento_fim_kNm=40,mcl=-20)
        self.assertFalse(conferir_equilibrio(BASE,internos=[t])["exige_justificativa"])
        eq = conferir_equilibrio(BASE,criticas=[(3000,10)],internos=[t])
        self.assertTrue(eq["exige_justificativa"])
        self.assertEqual(eq["aumentos_cortante"][0]["inicio_mm"],500)

    def test_obra_cortante_suficiente_mas_cresce(self):
        t = dict(metodo=TRACIONADA,lb=3000,m1=-100,m2=20,mcl=-50.)
        eq = conferir_cortante_obra(t,80.)
        self.assertLess(eq["v_min_kN"],80.)
        self.assertTrue(eq["bloqueia"])
        self.assertIn("cortante médio cresce",eq["mensagem"])
        t.update(mcl=-30.)
        self.assertFalse(conferir_cortante_obra(t,80.)["bloqueia"])

    def test_resolucao_da_unidade_de_momento(self):
        t = dict(metodo=TRACIONADA,lb=3000,m1=-100,m2=20,mcl=-40.001)
        self.assertFalse(conferir_cortante_obra(t,80.)["bloqueia"])
        self.assertTrue(conferir_cortante_obra(t,80.,.01)["bloqueia"])


class FatorDoDiagrama(TestCase):
    c = replace(BASE,vao=12000,msd=33,vsd=44,nulo_esq=3000,x_max=6000,nulo_dir=9000)
    cb = 12.5*99/(2.5*99+3*68.0625+4*41.25+3*18.5625)

    def apoios(self,cb,lado="esquerdo"):
        outro = "direito" if lado=="esquerdo" else "esquerdo"
        return {lado:dict(titulo="Apoio "+lado,msd=99,aco=resistencia_aco(
                        P,NOME,345,CENTRO,lb=3000,cb=cb)),
                outro:dict(msd=99,mista=dict(metodo=DIST_SIMPL,uniforme=True))}

    def test_limita_antes_de_mcr_sem_arredondar_e_preserva_original(self):
        for lado in ("esquerdo","direito"):
            a = self.apoios(5,lado)
            checks,t = resultados_apoio(self.c,{},NOME,lado,a[lado],a)
            self.assertEqual(a[lado]["aco"]["cb"],5)
            self.assertAlmostEqual(t["cb"],self.cb)
            self.assertAlmostEqual(t["mrd"],93.71,2)
            self.assertGreater(checks[0][1],checks[0][2])
            self.assertIn("1,840491",t["origem_cb"])
            self.assertAlmostEqual(t["controle_cb"]["ma_kNm"],68.0625 if lado=="esquerdo" else 18.5625)

    def test_conservador_e_memoria(self):
        r = verifica(self.c)
        for fornecido in (1.,1.84,5.):
            a = self.apoios(fornecido)
            _,t = resultados_apoio(self.c,r,NOME,"esquerdo",a["esquerdo"],a)
            self.assertAlmostEqual(t["cb"],min(fornecido,self.cb))
            meta = {"resistências_por_trecho":[t]}
            eq = {v.nome:v.resultado for k,v in desenvolvimento(self.c,r,r["checks"],meta) if k=="eq"}
            self.assertAlmostEqual(eq["C_b_diag"],self.cb)
            self.assertAlmostEqual(eq["C_b"],t["cb"])
            self.assertAlmostEqual(eq["M_cr"],t["mcr"])

    def test_parabola_assimetrica_maximo_interno_ou_em_extremidade(self):
        # M(x) = 100 − 25 (x−3,5)² em 6 m. Verificar também o espelho.
        for lado,me,md in (("direito",206.25,56.25),("esquerdo",56.25,206.25)):
            for lb, maximo in ((800,56.25),(2000,93.75),(4000,100),(6000,206.25)):
                d = cb_uniforme_l1(6000,lado,lb,5,100,me,md)
                self.assertAlmostEqual(d["mmax_kNm"],maximo)

    def test_sem_inferencia_por_simetria(self):
        for metodo,confirmado in ((DIST_SIMPL,False),(DIST_MCR,True)):
            a = self.apoios(1.33)
            a["direito"]["mista"].update(metodo=metodo,uniforme=confirmado)
            _,d = resultados_apoio(self.c,{},NOME,"esquerdo",a["esquerdo"],a)
            self.assertNotIn("controle_cb",d)
            self.assertEqual(d["cb"],1.33)

    @patch("interface_fases.st")
    def test_origem_fator_manual_somente_quando_necessaria(self,st):
        for cb,uniforme,referencia,pendente in ((1,False,"",False),(5,True,"",False),
                                               (1.8,False,"",True),(1.8,False,"Controle 31",False)):
            a = self.apoios(cb)
            a["esquerdo"]["aco"]["titulo"] = a["esquerdo"]["titulo"]
            a["direito"]["mista"]["uniforme"]=uniforme
            form = Mock(valores={})
            form.text_input.return_value=referencia
            faltas = []
            orientar_apoios(form,a,12000,3000,6000,9000,33,"kN·m",1.,faltas)
            self.assertEqual(bool(faltas),pendente)
            self.assertEqual(form.text_input.called,cb>1 and not uniforme)
            if referencia:
                self.assertIn(referencia,a["esquerdo"]["aco"]["origem_cb"])
