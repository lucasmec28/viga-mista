"""Variações compatíveis de momento no comprimento destravado."""
from dataclasses import replace
from pathlib import Path
from random import Random
from unittest import TestCase

from streamlit.testing.v1 import AppTest
from calculo import Caso, Perfil, verifica
from equacoes import desenvolvimento
from equilibrio import limite_cb_parcial
from fases import CENTRO, resistencia_aco
from interface_fases import BIAP, FIXA, resultados_apoio


class PicoParcial(TestCase):
    def test_espelho_e_memoria(self):
        p=Perfil.soldado(400,90,90,10,10,6)
        v=Caso(p,16000,345,30,30000,50,140,1500,1500,120,True,19,450,110,125,20,
               1,0,150,75,0,True,None,360,60,9000,False,nulo_esq=1500,nulo_dir=16000,exige_completa=True)
        for lado,outro in (("esquerdo","direito"),("direito","esquerdo")):
            c=v if lado=="esquerdo" else replace(v,nulo_esq=0,nulo_dir=14500,x_max=7000)
            aco=resistencia_aco(p,"",345,CENTRO,lb=6000,cb=3.5)
            self.assertGreater(aco["mrd"],75)
            a={lado:dict(titulo="Apoio",msd=75,aco=aco),outro:dict(titulo="Outro",msd=0)}
            r=verifica(c)
            linhas,d=resultados_apoio(c,r,"",lado,a[lado],a)
            self.assertLess(linhas[0][2],75)
            self.assertEqual(d["cb"],1)
            self.assertAlmostEqual(d["limite_cb"]["teto"],3.125)
            self.assertAlmostEqual(resistencia_aco(p,"",345,CENTRO,lb=6000,cb=3.125)["mrd"],70.759082,5)
            eq={v.nome:v.resultado for k,v in desenvolvimento(
                c,r,r["checks"],{"resistências_por_trecho":[d]}) if k=="eq"}
            self.assertAlmostEqual(eq["C_b_teto"],3.125)
            aco["cb"]=3.125
            _,d=resultados_apoio(c,r,"",lado,a[lado],a)
            self.assertNotIn("limite_cb",d)

    def test_nao_bloqueia_diagramas_possiveis(self):
        gerador=Random(3151)
        for _ in range(500):
            ze=gerador.randint(1,5000)
            zd=gerador.randint(10000,16000)
            pico=gerador.randint(ze+1,zd-1)
            me,mp,md=[gerador.randint(1,450) for _ in range(3)]
            if zd==16000:
                md=0
            apoios={"esquerdo":{"msd":me},"direito":{"msd":md}}
            pts=[(0,-me),(ze,0),(pico,mp),(zd,0)]
            if zd<16000:
                pts.append((16000,-md))
            tramos=list(zip(pts,pts[1:]))
            def modulo(x):
                return next(abs(m+(n-m)*(x-u)/(w-u)) for (u,m),(w,n) in tramos if u<=x<=w)
            vsd=max(abs(n-m)*1000/(w-u) for (u,m),(w,n) in tramos)
            for lado in apoios:
                lb=gerador.randint(200,16000)
                a=0 if lado=="esquerdo" else 16000-lb
                m=max(modulo(a),modulo(a+lb),*[abs(v) for x,v in pts if a<=x<=a+lb])
                s=sum(k*modulo(a+i*lb/4) for i,k in enumerate((3,4,3),1))
                cb=12.5*m/(2.5*m+s)
                dados=dict(metodo=CENTRO,lb=lb,cb=cb)
                self.assertIsNone(limite_cb_parcial(lado,dados,apoios,16000,ze,pico,zd,mp,vsd=vsd))

    def test_volta_do_tramo_continuo(self):
        a=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60).run()
        def opcao():
            return next(w for w in a.checkbox if w.label.startswith("Conferir esforços da fase"))
        opcao().uncheck().run()
        for vinculo in (FIXA,BIAP):
            a.selectbox("vm/0/Vínculos da viga na fase final").select(vinculo).run()
            self.assertFalse(a.exception)
            if vinculo==FIXA:
                self.assertTrue(any(w.label.startswith("Construção • momento positivo") for w in a.number_input))
        self.assertFalse(opcao().value)
