"""Tabela L.1. A carga é uma declaração da combinação. A leitura é uma ordenada."""
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil, verifica
from cortantes import corte_principal
from equilibrio import conferir_equilibrio
from fases import DIST_MCR, DIST_SIMPL, TRACIONADA
from interacao import MODELO_CORTE, MODELO_CRITICAS
from interface_fases import FIXA, MISTA, resultados_apoio
from test_memorias_082 import blocos


LADOS = ("esquerdo", "direito")
C = Caso(Perfil.soldado(400,170,170,12,12,8),12000,345,30,30000,50,130,1500,1500,
         120,False,19,450,100,110,15,2,50,150,75,80,False,None,50,66.667,6000,False,3000,9000)
LOTE = MODELO_CORTE+"B;3000;6000;9000;50;75"
SECOES = MODELO_CRITICAS+"B;6000;4500;37,5"


class Uniforme(unittest.TestCase):
    def setUp(self):
        self.a = {lado:dict(titulo=lado,msd=150,mista=dict(metodo=DIST_SIMPL,uniforme=True,
                            area=500,fys=500,cobr_eixo=35)) for lado in LADOS}

    def test_leitura_e_forca_no_mesmo_ponto(self):
        r = verifica(C)
        leituras = [(4500,37.5)]
        d = conferir_equilibrio(C,self.a,leituras)
        self.assertFalse(d["bloqueia"])
        for lado in LADOS:
            args = C,r,None,lado,self.a[lado],self.a
            self.assertAlmostEqual(resultados_apoio(*args,leituras=leituras)[1]["cdist"],1.67)
            for pontos in (leituras, []):  # O pico já foi separado das seções adicionais.
                eq = conferir_equilibrio(C,self.a,pontos,cargas_concentradas=True)
                self.assertTrue(eq["bloqueia"])
                self.assertTrue(eq["diagrama"]["bloqueia"])
                self.assertFalse(eq["exige_justificativa"])
                self.assertIn("força concentrada",eq["mensagem"])
                with self.assertRaisesRegex(ValueError,"Tabela L.1.*Mcr"):
                    resultados_apoio(*args,leituras=pontos,cargas_concentradas=True)

    def test_um_apoio_basta_e_diagnosticos_coexistem(self):
        self.a["esquerdo"].pop("mista")
        eq = conferir_equilibrio(replace(C,vsd=60.),self.a,[(4500,30.)],cargas_concentradas=True)
        for texto in ("força concentrada","66,667 kN","Seção crítica","37,5 kN·m"):
            self.assertIn(texto,eq["mensagem"])
        self.a["direito"]["mista"].update(metodo=DIST_MCR)
        eq = conferir_equilibrio(C,self.a,[(4500,30.)],cargas_concentradas=True)
        self.assertFalse(eq["bloqueia"])
        self.assertIsNone(eq["diagrama"])

    def test_secante_entre_zero_arredondado_e_m2(self):
        # M(x) = −300 + 200x − 20x² em metros. Em x = 1,83801 m, V = 126,4796 kN.
        c = replace(C,vao=10000,nulo_esq=1838,x_max=5000,nulo_dir=8162,msd=200,vsd=200)
        for lado,outro in (LADOS,LADOS[::-1]):
            aco = dict(metodo=TRACIONADA,lb=1838.02,m1=-300,m2=.038,mcl=-133.090)
            a = {lado:dict(msd=300,aco=aco),outro:dict(msd=300,mista=self.a[outro]["mista"])}
            for ze in (1838.,1837.722):
                d = conferir_equilibrio(replace(c,nulo_esq=ze,nulo_dir=10000-ze),a)
                self.assertFalse(d["bloqueia"])
                self.assertEqual(d["v_min_kN"],200.)
                self.assertFalse(corte_principal(d,677.455))
                self.assertAlmostEqual(d["v_secante_kN"],181.6198)
                if ze == 1838.:
                    menor = min(d["trechos"],key=lambda t:t["fim_mm"]-t["inicio_mm"])
                    self.assertAlmostEqual(menor["v_min_kN"],126.4796)
            d = conferir_equilibrio(replace(c,vsd=150.),a)
            self.assertTrue(d["bloqueia"])
            self.assertEqual(corte_principal(d,160.)[0][1],200.)
            aco["m2"] = .1
            erro = conferir_equilibrio(c,a)
            self.assertIn("M2",erro["mensagem"])
            self.assertTrue(erro["bloqueia"])
            self.assertAlmostEqual(erro["v_min_kN"],5000.,6)
            aco["m2"] = .038
            del a[outro]["mista"]
            livre = conferir_equilibrio(c,a)
            self.assertAlmostEqual(livre["v_min_kN"],1900.,6)
            self.assertTrue(livre["exige_justificativa"])
        r = verifica(c)
        itens = blocos(c,r,r["checks"],{"equilibrio_elu":d})
        self.assertIn("pela parábola da Tabela L.1 nas abscissas",str(itens))


class Tela(unittest.TestCase):
    def rodar(self,*pares):
        for nome,valor in pares:
            campo = next(w for tp in ("number_input","selectbox","radio","checkbox","text_area")
                         for w in self.t.get(tp) if w.label.startswith(nome))
            campo.set_value(valor)
        self.botao.reset_mock()
        self.t.run()
        self.assertFalse(self.t.exception)
        return json.loads(next(b.args[1] for b in self.botao.call_args_list if b.args[0]=="Exportar caso em JSON"))

    def setUp(self):
        self.botao = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.t = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=45)
        self.rodar()
        self.rodar(("Vínculos da viga",FIXA),("Vão da viga",12000.),("Perfil de aço","Entrada manual"),
                   ("Nervuras em relação","Paralelas"))
        self.rodar(("Altura d (",400.),("Largura da mesa inferior",170.),("Largura da mesa superior",170.),
                   ("Espessura da mesa inferior",12.),("Espessura da mesa superior",12.),("Espessura da alma",8.),
                   ("Espaçamento longitudinal",90.),("Primeira estação",45.),("Momento positivo máximo",50.),
                   ("Cortante máximo de cálculo",66.667),("Primeiro ponto",3000.),("Segundo ponto",9000.),
                   ("Posição do máximo",6000.),("Momento negativo • apoio esquerdo",150.),
                   ("Momento negativo • apoio direito",150.),("Condição construtiva","Escorada conforme L.1.1.2 g"),
                   ("Construção • momento positivo",0.),("Construção • momento negativo",0.),
                   ("Construção • máximo",0.),("Há cargas concentradas",True))
        self.rodar(*[("Seção resistente • apoio "+lado,MISTA) for lado in LADOS])
        for lado in LADOS:
            for k,v in (("as",500.),("c",35.)):
                self.t.number_input(key=f"vm/0/final/{lado}/{k}").set_value(v)
        self.rodar(*[("Estabilidade com distorção • "+lado,DIST_SIMPL) for lado in LADOS])
        for lado in LADOS:
            self.t.checkbox(key=f"vm/0/final/{lado}/fonte_cdist").check()

    def test_pico_lote_e_reabertura(self):
        for x,m in ((4500.,37.5),(6000.,50.)):
            d = self.rodar(("Carga 1 • x",x),("Carga 1 • momento",m),("Regiões positivas",LOTE))
            self.assertEqual(d["situacao"],"PENDENTE")
            self.assertTrue(d["equilibrio_elu"]["bloqueia"])
            self.assertEqual(sum("força concentrada" in p for p in d["pendente"]),1)
            self.assertFalse(any("cdist" in a for a in d["resistências_por_trecho"]))
            self.assertEqual(d["seções_críticas"],[] if x == 6000 else [[x,m]])
        d = self.rodar(("Seções críticas do lote",SECOES))
        self.assertTrue(d["equilibrio_elu"]["bloqueia"])
        d = self.rodar(("Seções com cargas concentradas",0))
        self.assertFalse(d["equilibrio_elu"]["bloqueia"])
        self.assertFalse(d["escopo_sem_secoes_criticas"])
        self.assertEqual([s["secao_mm"] for s in d["secoes_criticas_lote"]],[4500.])
        self.assertEqual(sum("cdist" in a for a in d["resistências_por_trecho"]),2)
        d = self.rodar(("Confirmei que não há seções críticas",True))
        self.assertTrue(d["escopo_sem_secoes_criticas"])
        self.assertFalse(d["pendente"])
        self.t.file_uploader[0].upload("caso.json",json.dumps(d).encode(),"application/json")
        self.rodar()
        next(w for w in self.t.button if w.label.startswith("Importar caso")).click()
        self.assertEqual(d,self.rodar())
        d = self.rodar(("Seções críticas do lote",""))
        self.assertFalse(d["escopo_sem_secoes_criticas"])
        self.assertIn("zero seções"," ".join(d["pendente"]))
        d = self.rodar(("Seções com cargas concentradas",1))
        self.assertTrue(d["equilibrio_elu"]["bloqueia"])
