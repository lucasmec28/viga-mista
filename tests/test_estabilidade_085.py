"""Limites de resistência do aço e compatibilidade dos coeficientes. A12 a A14."""
from math import sqrt
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Perfil
from catalogos import perfil_catalogo
from equacoes import desenvolvimento
from fases import DIST_SIMPL, EXTERNO, TOPO, cdist_l1, limites_locais, resistencia_aco
from interface_fases import FIXA, MISTA
from memoria import conteudo


HP = "HP 310 × 79,0"
W = "W 310 × 38,7"
APP = Path(__file__).resolve().parents[1] / "app.py"


class Estabilidade(unittest.TestCase):
    def test_a12_hp_limite_da_mesa_antes_da_plastificacao(self):
        p = perfil_catalogo(HP)
        with self.assertRaisesRegex(ValueError,"FLM.*334,336"):
            resistencia_aco(p,HP,345,EXTERNO,mrd=370.)
        d = resistencia_aco(p,HP,345,EXTERNO,mrd=330.)
        self.assertAlmostEqual(d["mrd_flm"],334.335547213)
        self.assertAlmostEqual(d["teto_aco"],d["mrd_flm"])
        self.assertEqual(d["mrd"],330.)
        self.assertIn("Tabela D.1",d["criterio_flm"])

    def test_a12_mesa_compacta_e_esbelta(self):
        p = perfil_catalogo(W)
        self.assertAlmostEqual(limites_locais(p,W,345)["mrd_flm"],615400*345/1.1e6)
        p = Perfil.soldado(450,340,340,6,6,8)
        kc = 4/sqrt(438/8)
        wc = p.inercia/225
        self.assertAlmostEqual(limites_locais(p,"Entrada manual",345)["mrd_flm"],
                               .90*200000*kc*wc/(340/12)**2/1.1e6)

    def test_a13_l1_apoios_iguais_e_limites(self):
        d = cdist_l1(9000.,2250.,4500.,6750.,209./3,209.,209.)
        self.assertAlmostEqual(d["cdist"],1.67)
        self.assertAlmostEqual(d["m0_kNm"],209*4/3)
        self.assertAlmostEqual(d["psi"],.75)
        self.assertIn("Tabela L.1",d["origem_cdist"])
        with self.assertRaisesRegex(ValueError,"zero, pico, zero"):
            cdist_l1(9000.,1500.,4500.,6750.,209./3,209.,209.)
        with self.assertRaisesRegex(ValueError,"fora do intervalo"):
            cdist_l1(9000.,900.,4500.,8100.,64.,36.,36.)

    def test_a13_interpolacao_pelos_dois_eixos_e_espelho(self):
        # M0 de 100 kN·m. Para Ψ = 0,625 e razão 0,625 vale a média dos 4 nós.
        me,md = 62.5,62.5*.625
        meio = .5+(me-md)/800
        mp = 400*meio*(1-meio)-me*(1-meio)-md*meio
        semi = sqrt(mp/400)
        for esq,dir_,pico in [(me,md,meio),(md,me,1-meio)]:
            d = cdist_l1(8000.,8000*(pico-semi),8000*pico,8000*(pico+semi),mp,esq,dir_)
            self.assertAlmostEqual(d["m0_kNm"],100.)
            self.assertAlmostEqual(d["cdist"],(1.96+1.73+1.94+1.70)/4)

    def test_a14_altura_da_carga(self):
        p = perfil_catalogo(W)
        def calcular(c2,ref=""):
            return resistencia_aco(p,W,345,TOPO,lb=6500,cb=1.127,c2=c2,zg=155,ref_c2=ref)
        for ref in ("","  "):
            with self.assertRaisesRegex(ValueError,"C2 nulo"):
                calcular(0.,ref)
        ensaio = calcular(0.,"Análise simulada A14")
        self.assertIn("A14",ensaio["origem_c2"])
        self.assertAlmostEqual(ensaio["mrd"],79.69352968)
        self.assertAlmostEqual(calcular(.454)["mrd"],58.88286742)


class Tela(unittest.TestCase):
    def setUp(self):
        mc = patch("memoria.conteudo",wraps=conteudo)
        self.mc = mc.start()
        self.addCleanup(mc.stop)
        self.a = AppTest.from_file(str(APP),default_timeout=60).run()

    def preencher(self,pares):
        for chave,valor in pares.items():
            opcoes = [w for tipo in ("selectbox","number_input","text_input","checkbox")
                      for w in self.a.get(tipo) if w.key=="vm/0/"+chave or w.label.startswith(chave)]
            self.assertEqual(len(opcoes),1,chave)
            opcoes[0].set_value(valor)
        self.a.run()
        self.assertFalse(self.a.exception)
        return self.mc.call_args.args[3]

    def test_a12_a14_referencias_por_trecho(self):
        k = "obra/positivo/0/"
        self.preencher({"Perfil de aço":HP,k+"msd/kN·m":350.})
        self.preencher({k+"estabilidade":EXTERNO})
        d = self.preencher({k+"mrd/kN·m":370.})
        self.assertTrue(any("334,336" in v for v in d["pendente"]))
        self.assertTrue(any("teto por FLM" in q[0] and q[1]>q[2] for q in self.mc.call_args.args[2]))
        d = self.preencher({k+"mrd/kN·m":330.})
        self.assertTrue(any("referência do MRd" in v for v in d["pendente"]))
        d = self.preencher({k+"ref_mrd":"MC ensaio A12"})
        self.assertEqual(d["resistências_por_trecho"][0]["origem_resistencia"],"MC ensaio A12")
        self.preencher({"Perfil de aço":W,k+"msd/kN·m":70.,k+"estabilidade":TOPO})
        d = self.preencher({k+"lb":6500.,k+"c1":1.127,k+"c2":0.,k+"zg":155.})
        self.assertTrue(any("C2 nulo" in v for v in d["pendente"]))
        d = self.preencher({k+"ref_c2":"MC ensaio A14"})
        self.assertIn("A14",d["resistências_por_trecho"][0]["origem_c2"])

    def test_a12_apoio_reprova_pelo_teto_mesmo_sem_mrd_valido(self):
        k = "final/esquerdo/"
        self.preencher({"Perfil de aço":HP,"Vínculos da viga":FIXA})
        self.preencher({"final/positivo/kN·m":90.,"final/vsd":250.,"final/zero_e":2000.,
                        "final/xmax":3250.,"final/zero_d":6500.,k+"msd/kN·m":350.,
                        "final/direito/msd/kN·m":0.})
        self.preencher({k+"estabilidade":EXTERNO})
        d = self.preencher({k+"mrd/kN·m":370.})
        self.assertFalse(any(t["metodo"]==EXTERNO for t in d["resistências_por_trecho"]))
        c,r,checks,meta = self.mc.call_args.args[:4]
        falha, = [q for q in checks if "apoio esquerdo • teto por FLM" in q[0]]
        self.assertAlmostEqual(falha[2],334.335547213)
        self.assertIn("MRd de projeto pendente",falha[0])
        equacoes = {e.nome:e.resultado for t,e in desenvolvimento(c,r,checks,meta) if t=="eq"}
        self.assertAlmostEqual(equacoes["U_viga"],350/334.335547213*100)

    def test_a13_valor_manual_nao_altera_o_resultado_tabelado(self):
        lados = ["final/esquerdo/","final/direito/"]
        self.preencher({"Perfil de aço":"W 410 × 60,0","Vão da viga":8400.,
                        "Vínculos da viga":FIXA,"Primeira estação":160.,"Pinos por estação":2,
                        "Eixo a eixo até a viga • esquerdo":800.,"Eixo a eixo até a viga • direito":800.})
        self.preencher({"final/positivo/kN·m":125.,"final/vsd":238.096,"final/zero_e":2100.,
                        "final/xmax":4200.,"final/zero_d":6300.,**{k+"msd/kN·m":375. for k in lados}})
        self.preencher({k+"sec":MISTA for k in lados})
        d = self.preencher({k+campo:valor for k in lados for campo,valor in
                            (("dist",DIST_SIMPL),("as",800.),("c",30.))})
        self.assertTrue(any("confirme a carga uniforme" in v for v in d["pendente"]))
        d = self.preencher({k+campo:valor for k in lados for campo,valor in
                            (("fonte_cdist",True),("cdist",2.))})
        self.assertTrue(any("Cdist de comparação diverge" in v.value for v in self.a.warning))
        resultados = [r for r in d["resistências_por_trecho"] if r.get("metodo")==DIST_SIMPL]
        self.assertEqual(len(resultados),2)
        for r in resultados:
            self.assertAlmostEqual(r["cdist"],1.67)
            self.assertAlmostEqual(r["mrd"],369.114,places=3)
            self.assertLess(r["mrd"],r["msd"])
            self.assertIn("Tabela L.1",r["origem_cdist"])
