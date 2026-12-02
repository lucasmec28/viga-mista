from dataclasses import replace
from io import BytesIO
from pathlib import Path
import unittest

from docx import Document
from streamlit.testing.v1 import AppTest

from calculo import E, Perfil, flecha_por_momentos, folgas_pino, verifica
from catalogos import BITOLAS, perfil_catalogo
from equacoes import desenvolvimento
from memoria import criterio_governante_viga, utilizacao
from test_calculo import referencia


class PerfisEELS(unittest.TestCase):
    def test_tabela_gerdau(self):
        self.assertEqual(sum(nome.startswith("W ") for nome in BITOLAS),99)
        self.assertEqual(sum(nome.startswith("HP ") for nome in BITOLAS),8)
        for nome in BITOLAS:
            perfil_catalogo(nome).validar()
        self.assertEqual(BITOLAS["HP 310 × 132,0"],(314,313,18.3,18.3,245,167.5,28731))

    def test_geometria_mesas_desiguais_e_equilibrio_plastico(self):
        p=Perfil.soldado(400,200,140,16,10,8)
        invertido=Perfil.soldado(400,140,200,10,16,8)
        self.assertAlmostEqual(invertido.yc+p.yc,400)
        self.assertAlmostEqual(invertido.inercia,p.inercia)
        c=replace(referencia(),perfil=p)
        r=verifica(c)
        # Integração independente das tensões nas lâminas, a partir da base do aço.
        dy=.05
        laminas=[]
        for i in range(round(p.d/dy)):
            y=(i+.5)*dy
            b=200 if y<16 else 140 if y>390 else 8
            laminas.append((b*dy,y))
        self.assertAlmostEqual(sum(a*y for a,y in laminas)/p.area,p.yc,places=7)
        self.assertAlmostEqual(sum(a*(y-p.yc)**2 for a,y in laminas),p.inercia,delta=2)
        fyd=c.fy/1.1
        concreto=r["eta"]*r["fhd"]*1000
        alvo=(p.area-concreto/fyd)/2
        momento=concreto*(c.altura_laje-r["bloco"]/2)
        for a,y in reversed(laminas):
            comprimido=min(alvo,a)
            alvo-=comprimido
            momento+=(a-2*comprimido)*fyd*(p.d-y)
        self.assertAlmostEqual(momento/1e6,r["mrd"],places=4)
        for caso in (c,replace(c,perfil=invertido)):
            res=verifica(caso)
            eqs=[v for t,v in desenvolvimento(caso,res,res["checks"],{}) if t=="eq"]
            vals={f.nome:f.resultado for f in eqs}
            self.assertAlmostEqual(vals["M_Rd"],res["mrd"])
            self.assertAlmostEqual(vals["I_a"],caso.perfil.inercia)
            self.assertAlmostEqual(vals["η_mín"],res["eta_min"])
            self.assertAlmostEqual(vals["W_ef"],res["longa"].wef)
        with self.assertRaisesRegex(ValueError,"três vezes"):
            verifica(replace(c,perfil=Perfil.soldado(400,300,100,16,10,8)))

    def test_emh_e_resistencia_governante(self):
        self.assertEqual(folgas_pino(130,19,0),(55.5,55.5))
        self.assertEqual(folgas_pino(130,19,10.5),(66,45))
        for emh,rp in [(45,.6),(50,.75),(55.5,.75)]:
            self.assertEqual(verifica(replace(referencia(),emh=emh))["rp"],rp)
        linhas=[("Momento positivo",270.26,293.60,"kN·m",""),("Cortante vertical",144,272.05,"kN",""),
                ("Projeção do pino acima da fôrma",40,20,"mm","")]
        self.assertEqual(round(utilizacao(criterio_governante_viga(linhas)),2),.92)
        linhas[1]=("Cortante vertical",330,272.05,"kN","")
        self.assertEqual(criterio_governante_viga(linhas)[0],"Cortante vertical")

    def test_flecha_classica_e_superposicao(self):
        L=6000
        ia,ic,il=8e7,16e7,12e7
        q=9.0  # N/mm
        carga=40000.0  # N
        mu=q*L**2/(8*1e6)
        mp=carga*L/(4*1e6)
        parcelas=flecha_por_momentos(L,[ia,ic,il],[(mu,0),(0,mp),(mu,mp)])
        self.assertAlmostEqual(parcelas[0],5*q*L**4/(384*E*ia))
        self.assertAlmostEqual(parcelas[1],carga*L**3/(48*E*ic))
        self.assertAlmostEqual(parcelas[2],(5*q*L**4/384+carga*L**3/48)/(E*il))

    def test_interface_flecha_e_desenho_com_verificacao_bloqueada(self):
        from unittest.mock import patch
        from memoria import conteudo,word
        app_py=Path(__file__).resolve().parents[1]/"app.py"
        with patch("memoria.conteudo",wraps=conteudo) as mc:
            app=AppTest.from_file(str(app_py),default_timeout=25).run()
            next(w for w in app.selectbox if w.label=="Perfil de aço").select("Entrada manual").run()
            next(w for w in app.checkbox if w.label=="Conferir flecha (ELS)").check().run()
            next(w for w in app.number_input if w.label.startswith("M de carga uniforme em todo o vão · Pré-cura")).set_value(350.).run()
            next(w for w in app.radio if w.label=="Memória de cálculo").set_value("Completa").run()
            self.assertFalse(app.exception)
            caso,r,checks,meta,*_=mc.call_args.args
            row=next(l for l in checks if l[0]=="Flecha calculada por fases")
            self.assertGreater(row[1],row[2])
            eq={f.nome:f.resultado for t,f in desenvolvimento(caso,r,checks,meta) if t=="eq"}
            self.assertAlmostEqual(row[1],eq["δ_ELS"])
            self.assertEqual(len(Document(BytesIO(word(conteudo(*mc.call_args.args)))).inline_shapes),3)
            next(w for w in app.number_input if w.label=="Espessura da alma (mm)").set_value(1.0).run()
            self.assertTrue(app.error)
            self.assertEqual(len(app.get("image")),2)
            self.assertFalse(app.metric)
