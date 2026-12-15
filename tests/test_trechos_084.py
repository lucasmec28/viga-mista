"""A01. FLT no trecho entre as contenções mais próximas dos apoios."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from catalogos import perfil_catalogo
from fases import TRACIONADA, EXTERNO
from interface_fases import FIXA
from intervalos import DOCUMENTAR, limites_internos, trechos_negativos, trecho_interno
from memoria import conteudo, word, pdf

APP = Path(__file__).resolve().parents[1]/"app.py"
NOME = "W 410 × 38,8"


def apoios(le,ld,me=-143.,md=-143.):
    return {lado:dict(msd=200.,aco=dict(metodo=TRACIONADA,lb=lb,m2=m2))
            for lado,lb,m2 in (("esquerdo",le,me),("direito",ld,md))}


class Intervalos(unittest.TestCase):
    def test_regioes_positivas_e_limites(self):
        self.assertIsNone(limites_internos(10000.,2000.,8000.,apoios(10000.,10000.)))
        self.assertIsNone(limites_internos(10000.,2000.,8000.,apoios(2000.,2000.)))
        self.assertIsNone(limites_internos(10000.,2000.,8000.,apoios(5000.,5000.)))
        self.assertEqual(limites_internos(10000.,2000.,8000.,apoios(500.,500.)),(500.,9500.))
        self.assertEqual(trechos_negativos(500.,9500.,[3000.,7000.],2000.,8000.),
                         [(500.,3000.),(7000.,9500.)])
        self.assertEqual(trechos_negativos(500.,9500.,[2000.,8000.],2000.,8000.),
                         [(500.,2000.),(8000.,9500.)])
        # A mesa pode ficar comprimida em duas partes do mesmo Lb.
        self.assertEqual(trechos_negativos(500.,9500.,[],2000.,8000.),[(500.,9500.)])

    def test_trechos_incompativeis(self):
        for intervalos, aviso in [(apoios(5000.,6000.),"sobrepõem"),
                                   (apoios(5000.,5000.,45.,50.),"mesma contenção"),
                                   (apoios(10001.,500.),"ultrapassa")]:
            with self.assertRaisesRegex(ValueError,aviso):
                limites_internos(10000.,2000.,8000.,intervalos)
        for pontos in [[500.],[400.],[9600.],[4500.,4500.],[3200.,3100.]]:
            with self.assertRaisesRegex(ValueError,"ordem crescente"):
                trechos_negativos(500.,9500.,pontos,2000.,8000.)

    def test_uma_articulacao_e_sem_lb_conhecido(self):
        a=apoios(500.,0.)
        a["direito"]={"msd":0.}
        self.assertEqual(limites_internos(10000.,2000.,10000.,a),(500.,10000.))
        a["direito"]={"msd":100.,"aco":{"metodo":EXTERNO}}
        self.assertEqual(limites_internos(10000.,2000.,8000.,a),(500.,None))

    def test_extremo_direito_governa(self):
        check,d=trecho_interno(perfil_catalogo(NOME),NOME,345,500.,8500.,-100.,-130.,80.)
        self.assertEqual((check[1],d["m1"],d["m2"],d["lb"]),(130.,-130.,-100.,8000.))
        self.assertEqual((d["momento_inicio_kNm"],d["momento_fim_kNm"]),(-100.,-130.))
        with self.assertRaisesRegex(ValueError,"M1"):
            trecho_interno(perfil_catalogo(NOME),NOME,345,500.,8500.,-100.,-130.,-145.)


class Fluxo(unittest.TestCase):
    def setUp(self):
        espiao=patch("memoria.conteudo",wraps=conteudo)
        self.mc=espiao.start()
        self.addCleanup(espiao.stop)
        self.a=AppTest.from_file(str(APP),default_timeout=45).run()
        self.a.selectbox(key="vm/0/Perfil de aço").set_value(NOME)
        self.a.selectbox(key="vm/0/Vínculos da viga na fase final").set_value(FIXA)
        self.a.number_input(key="vm/0/Vão da viga entre eixos de apoio (mm)").set_value(10000.)
        self.a.selectbox(key="vm/0/Pinos por estação transversal").set_value(2)
        for lado in ("esquerdo","direito"):
            self.a.number_input(key=f"vm/0/Eixo a eixo até a viga • {lado} (mm)").set_value(800.)
        self.a.run()
        self.preencher({"positivo/kN·m":100.,"vsd":120.,"zero_e":2113.249,
                        "xmax":5000.,"zero_d":7886.751,"esquerdo/msd/kN·m":200.,"direito/msd/kN·m":200.})
        for lado in ("esquerdo","direito"):
            self.a.selectbox(key=f"vm/0/final/{lado}/estabilidade").set_value(TRACIONADA)
        self.a.run()
        self.d=self.preencher({lado+"/"+k:v for lado in ("esquerdo","direito")
                             for k,v in (("lb",500.),("m2/kN·m",-143.),("mcl/kN·m",-170.75))})

    def preencher(self,valores):
        for k,v in valores.items():
            self.a.number_input(key="vm/0/final/"+k).set_value(v)
        self.a.run()
        self.assertFalse(self.a.exception)
        return self.mc.call_args.args[3]

    def test_a01_governa_em_todas_as_saidas(self):
        d=self.d
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertAlmostEqual(d["utilização_ELU_viga"],1.36033159126)
        self.assertIn("trecho de 500 a 9500",d["critério_ELU_viga"])
        t=d["resistências_por_trecho"][-1]
        self.assertEqual((t["lb"],t["m1"],t["m2"],t["mcl"]),(9000.,-143.,-143.,100.))
        self.assertAlmostEqual(t["cb"],3.2657342657)
        self.assertAlmostEqual(t["mrd"],105.1214284213)
        self.assertEqual(self.a.metric[2].value,"1,36")
        for nivel in ("Simplificada","Detalhada","Completa"):
            blocos=conteudo(*self.mc.call_args.args[:6],nivel)
            doc=Document(BytesIO(word(blocos)))
            textos=" ".join(p.text for p in doc.paragraphs)
            self.assertIn("REPROVADO nas verificações",textos)
            self.assertIn("trecho de 500 a 9500",textos)
            if nivel != "Completa":
                self.assertTrue(pdf(blocos).startswith(b"%PDF-"))

    def test_alterar_lb_invalida_ordenadas_das_secoes_antigas(self):
        dados = self.preencher({lado+"/"+k:v for lado in ("esquerdo","direito")
                                for k,v in (("lb",2000.),("m2/kN·m",-8.),("mcl/kN·m",-92.))})
        self.assertEqual(dados["formulario"]["final/esquerdo/m2/kN·m"], -8.)
        novo = self.preencher({"esquerdo/lb":500., "direito/lb":500.})
        for lado in ("esquerdo", "direito"):
            for k in ("m2","mcl"):
                self.assertIsNone(novo["formulario"][f"final/{lado}/{k}/kN·m"])
        self.assertNotEqual(novo["situacao"],"ATENDE")
        self.assertTrue(any("O trecho mudou" in w.value for w in self.a.warning))
        corrigido = self.preencher({lado+"/"+k:v for lado in ("esquerdo","direito")
                                    for k,v in (("m2/kN·m",-143.),("mcl/kN·m",-170.75))})
        self.assertAlmostEqual(corrigido["utilização_ELU_viga"],1.36033159126)

    def test_contencao_intermediaria_e_dados_ausentes(self):
        self.preencher({"intervalos/n":1})
        d=self.preencher({"intervalos/x/0":5000.})
        self.assertIn("2750 mm"," ".join(d["pendente"]))
        d=self.preencher({"intervalos/m/2750.0/kN·m":-20.,"intervalos/m/7250.0/kN·m":39.25})
        self.assertIn("entre os zeros"," ".join(d["pendente"]))
        d=self.preencher({"intervalos/m/2750.0/kN·m":39.25})
        trechos=d["resistências_por_trecho"][-2:]
        self.assertEqual([t["lb"] for t in trechos],[4500.,4500.])
        self.assertEqual([t["mcl"] for t in trechos],[39.25,39.25])
        self.assertTrue(any("confirme as contenções" in v for v in d["pendente"]))
        next(c for c in self.a.checkbox if c.label.startswith("Confirmei todas as contenções")).check().run()
        self.assertTrue(self.mc.call_args.args[3]["formulario"]["final/intervalos/confirmado"])
        d=self.preencher({"intervalos/x/0":5100.})
        self.assertFalse(d["formulario"]["final/intervalos/confirmado"])
        self.assertIn("2800 mm"," ".join(d["pendente"]))

    def test_documento_especifico_e_migracao(self):
        # Reabre a combinação anterior, que ainda não continha campos de FLT interna.
        f={k:v for k,v in self.d["formulario"].items() if not k.startswith("final/intervalos/")}
        payload=json.dumps({"formato":self.d["formato"],"versão":"0.8.3","formulario":f})
        self.a.file_uploader[0].upload("anterior.json",payload.encode(),"application/json").run()
        self.a.button[0].click().run()
        self.assertFalse(self.a.exception)
        self.assertEqual(self.mc.call_args.args[3]["situacao"],"REPROVADO")
        self.a.selectbox(key="vm/1/final/intervalos/metodo").set_value(DOCUMENTAR).run()
        meta=self.mc.call_args.args[3]
        self.assertIn("mesa inferior de 500 a 9500"," ".join(meta["verificacoes_externas_pendentes"]))
        campo=next(w for w in self.a.text_input if str(w.key).endswith("/flt_interna"))
        campo.set_value("MC-FLT-004-R3 • item 8").run()
        refs=self.mc.call_args.args[3]["referencias_externas_registradas"]
        self.assertTrue(any(r["referencia"]=="MC-FLT-004-R3 • item 8" for r in refs))

    def test_unidades_e_reabertura_da_lista(self):
        self.preencher({"intervalos/n":1})
        self.preencher({"intervalos/x/0":5000.})
        d=self.preencher({"intervalos/m/2750.0/kN·m":39.25,"intervalos/m/7250.0/kN·m":39.25})
        next(c for c in self.a.checkbox if c.label.startswith("Confirmei todas as contenções")).check().run()
        self.a.radio(key="vm/0/Unidade dos momentos").set_value("kgf·m").run()
        self.assertFalse(self.a.exception)
        meta=self.mc.call_args.args[3]
        self.assertEqual(meta["formulario"]["final/intervalos/m/2750.0/kgf·m"],3925.)
        self.assertTrue(meta["formulario"]["final/intervalos/confirmado"])
        self.assertEqual(meta["resistências_por_trecho"],d["resistências_por_trecho"])
        payload=json.dumps({k:meta[k] for k in ["formato","versão","formulario"]})
        self.a.file_uploader[0].upload("reabrir.json",payload.encode(),"application/json").run()
        self.a.button[0].click().run()
        self.assertFalse(self.a.exception)
        self.assertEqual(self.mc.call_args.args[3]["formulario"],meta["formulario"])
        self.assertEqual(self.mc.call_args.args[3]["resistências_por_trecho"],d["resistências_por_trecho"])
