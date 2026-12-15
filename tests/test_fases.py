from dataclasses import replace
from io import BytesIO
import json
from math import pi,sqrt
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, VERSAO
from calculo import verifica, Perfil, secao_critica
from catalogos import BITOLAS, perfil_catalogo
from equacoes import desenvolvimento
from fases import (CENTRO, CONTINUA, CRITICO, DIST_MCR, DIST_SIMPL, EXTERNO, TOPO, TRACIONADA,
                   negativo_misto, resistencia_aco)
from interface_fases import FIXA, MISTA
from memoria import conteudo, criterio_governante_viga, word
from propriedades_gerdau import TORSOES
from test_calculo import referencia

NOME="W 310 × 38,7"
APP=Path(__file__).resolve().parents[1]/"app.py"


class Fases(unittest.TestCase):
    def test_aco_gerdau_e_carga_no_topo(self):
        p=perfil_catalogo(NOME)
        self.assertEqual(set(TORSOES),set(BITOLAS))
        self.assertEqual(TORSOES[NOME],(615.4,727,13.20,163728))
        self.assertAlmostEqual(resistencia_aco(p,NOME,345,CONTINUA)["mrd"],615400*345/1.1e6)
        iy,it,cw=727e4,13.20e4,163728e6
        for lb in (300,2000,4000,6500):
            m0=pi/lb*sqrt(200000*iy*(77000*it+pi**2*200000*cw/lb**2))/1e6
            r=resistencia_aco(p,NOME,345,CENTRO,lb=lb)
            self.assertAlmostEqual(m0,r["mcr"])
            self.assertAlmostEqual(r["mrd"],resistencia_aco(p,NOME,345,CRITICO,mcr=m0)["mrd"])
            base=resistencia_aco(p,NOME,345,CENTRO,lb=lb,cb=1.127)
            topo=resistencia_aco(p,NOME,345,TOPO,lb=lb,cb=1.127,c2=.454,zg=155)
            self.assertLess(topo["mcr"],base["mcr"])
        a=resistencia_aco(p,NOME,345,TRACIONADA,lb=4000,m1=-100,m2=50,mcl=10)
        self.assertAlmostEqual(a["cb"],3.6)
        with self.assertRaises(ValueError):
            resistencia_aco(p,NOME,345,TRACIONADA,lb=4000,m1=-100,m2=-120,mcl=0)
        assim=Perfil.soldado(350,180,165,10,9,6)
        with self.assertRaisesRegex(ValueError,"mesas iguais"):
            resistencia_aco(assim,"Entrada manual",345,CENTRO,lb=4000)
        self.assertEqual(resistencia_aco(assim,"Entrada manual",345,EXTERNO,mrd=87)["mrd"],87)

    def test_zeros_e_nao_compartilhamento_de_pinos(self):
        c=replace(referencia(),vao=6500,x_max=3250,nulo_esq=1000,nulo_dir=5500,primeira=250,passo=250)
        r=verifica(c)
        self.assertEqual(r["b"],1125)
        self.assertEqual((r["ne"],r["nd"]),(8,8))
        self.assertEqual(secao_critica(c,r,2000,100,110),(0,3))
        with self.assertRaises(ValueError):
            secao_critica(c,r,750,100,110)
        with self.assertRaises(ValueError):
            verifica(replace(c,nulo_dir=3100))
        for lado in ("esquerdo","direito"):
            n=negativo_misto(c,r,"W 460 × 52,0",lado,150,500,30,DIST_MCR,mcr=1e6)
            self.assertEqual(n["pinos"],3)
            self.assertEqual(n["chi"],1)
            self.assertGreater(n["ineg"],c.perfil.inercia)

    def test_flexao_negativa_por_integracao_da_secao_e_equacoes(self):
        p=Perfil.soldado(310,165,165,10,10,6)
        c=replace(referencia(),perfil=p,x_max=4500,nulo_esq=1250,nulo_dir=7600)
        r=verifica(c)
        n=negativo_misto(c,r,"Entrada manual","esquerdo",240,500,30,DIST_SIMPL,cdist=1.5)
        # Soma das forças e dos momentos de dois blocos de mesa e dois blocos de alma.
        y0=p.d/2+n["desloc"]
        blocos=[(0,p.tf,p.bf,1),(p.tf,y0,p.tw,1),(y0,p.d-p.tf,p.tw,-1),(p.d-p.tf,p.d,p.bf,-1)]
        forcas=[(b*(fim-ini)*c.fy/1.1*s,(ini+fim)/2) for ini,fim,b,s in blocos]
        forcas.append((-240*500/1.15,p.d+c.altura_laje-30))
        self.assertAlmostEqual(sum(f for f,y in forcas),0,places=6)
        self.assertAlmostEqual(-sum(f*y for f,y in forcas)/1e6,n["msec"])
        self.assertLess(n["mrd"],n["msec"])
        for detalhe in [n,resistencia_aco(p,"Entrada manual",345,TOPO,lb=4000,cb=1.127,c2=.454,zg=155)]:
            meta={"resistências_por_trecho":[dict(detalhe,titulo="Trecho",mesa="inferior")]}
            eq={e.nome:e.resultado for tipo,e in desenvolvimento(c,r,r["checks"],meta) if tipo=="eq"}
            self.assertAlmostEqual(eq["M_neg" if detalhe is n else "M_perfil"],detalhe["mrd"])
            self.assertAlmostEqual(eq["b"],r["b"])
        with self.assertRaises(ValueError):
            negativo_misto(c,r,"Entrada manual","esquerdo",4000,500,30,DIST_MCR,mcr=500)

    def test_fluxo_engastado_por_fases_e_exportacoes(self):
        with patch("memoria.conteudo",wraps=conteudo) as mc:
            a=AppTest.from_file(str(APP),default_timeout=25).run()
            def valor(tipo,key,v):
                getattr(a,tipo)(key="vm/0/"+key).set_value(v)
            from fechamento import MODO, ESTUDO
            valor("selectbox",MODO,ESTUDO)
            valor("selectbox","Vínculos da viga na fase final",FIXA)
            a.run()
            self.assertFalse(a.metric)
            self.assertEqual(len(a.get("image")),2)
            for k,v in {"final/positivo/kN·m":80.,"final/vsd":180.,"final/zero_e":1250.,
                        "final/zero_d":5300.,"final/xmax":3150.,"final/esquerdo/msd/kN·m":215.,
                        "final/direito/msd/kN·m":20.,"obra/positivo/0/msd/kN·m":55.,
                        "obra/negativo/0/msd/kN·m":0.,"obra/vsd":50.}.items():
                valor("number_input",k,v)
            a.run()
            self.assertFalse(a.success)
            valor("selectbox","obra/positivo/0/estabilidade",TOPO)
            valor("selectbox","final/esquerdo/estabilidade",CENTRO)
            valor("selectbox","final/direito/sec",MISTA)
            a.run()
            valor("selectbox","obra/positivo/0/diagrama","Carga uniforme no vão inteiro, momentos de extremidade nulos")
            for k,v in {"obra/positivo/0/lb":4000.,"obra/positivo/0/zg":155.,"final/esquerdo/lb":5000.,
                        "final/direito/as":185.,"final/direito/c":25.,"final/direito/mcr_dist/kN·m":400.}.items():
                valor("number_input",k,v)
            a.run()
            self.assertFalse(a.exception)
            self.assertTrue(any("REPROVADO" in m.value for m in a.error))
            # O trecho simples de obra tem 4 m entre contenções, distinto do
            # vão final. A carga uniforme exige 4 × 55 / 4 = 55 kN.
            self.assertTrue(any("55 kN" in erro and "50 kN" in erro
                                for erro in mc.call_args.args[3]["pendente"]))
            valor("number_input","obra/vsd",55.)
            a.run()
            self.assertFalse(a.exception)
            self.assertTrue(any("REPROVADO" in m.value for m in a.error))
            args=mc.call_args.args
            c,r,checks,meta,pend,figs,niv=args
            self.assertEqual(meta["pendente"],[])
            self.assertEqual(criterio_governante_viga(checks)[0],"Momento negativo • apoio esquerdo")
            for nivel in ("Simplificada","Detalhada","Completa"):
                doc=Document(BytesIO(word(conteudo(c,r,checks,meta,pend,figs,nivel))))
                self.assertTrue(any("REPROVADO" in par.text for par in doc.paragraphs))
            payload=json.dumps({"formato":FORMATO,"versão":VERSAO,"formulario":meta["formulario"]})
            a.file_uploader[0].upload("tramo.json",payload.encode(),"application/json").run()
            a.button[0].click().run()
            self.assertFalse(a.exception)
            self.assertEqual(mc.call_args.args[3]["verificações"],meta["verificações"])
